"""FastAPI SSE server for the Customer Support & Account Operations Agent (Milestone 8.2)."""

import contextlib
import logging
import os
from pathlib import Path
import sys
import threading
import time
from typing import Any, Optional
import uuid

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from customer_support_account_operations_agent.agents.conversational_support_agent import (
    create_conversational_support_agent,
    get_sanitized_system_prompt,
)
from customer_support_account_operations_agent.agents.optimized_support_agent import (
    STATEFUL_TOOL_NAMES,
)
from customer_support_account_operations_agent.api.auth import (
    create_access_token,
    find_account_by_identifier,
    get_current_account_id,
)
from customer_support_account_operations_agent.api.chat_store import (
    DEFAULT_CHAT_DB_PATH,
    ChatHistoryStore,
)
from customer_support_account_operations_agent.api.schemas import (
    AccountSummary,
    ChatStreamRequest,
    HealthResponse,
    LoginRequest,
    LoginResponse,
    ThreadDetailResponse,
    ThreadSummary,
)
from customer_support_account_operations_agent.api.streaming import (
    TokenStreamSanitizer,
    extract_reasoning_and_text_from_chunk,
    format_sse,
)
from customer_support_account_operations_agent.database import db
from customer_support_account_operations_agent.database.seed_data import seed
from customer_support_account_operations_agent.optimization.model_router import (
    TieredModelRouter,
)
from customer_support_account_operations_agent.optimization.semantic_cache import (
    SemanticCache,
)
from customer_support_account_operations_agent.security.action_guard import (
    DeterministicActionGuard,
)
from customer_support_account_operations_agent.security.injection_shield import (
    InjectionShield,
)
from customer_support_account_operations_agent.security.pii_masker import (
    PresidioPIIMasker,
)
from customer_support_account_operations_agent.tools.policy_tools import get_retriever
from utils.config import PROVIDER_MODELS

logger = logging.getLogger(__name__)

DEFAULT_CHECKPOINT_DB_PATH = (
    Path(__file__).resolve().parent.parent / "database" / "checkpoints.db"
)
FRONTEND_DIST_DIR = Path(__file__).resolve().parent.parent / "frontend" / "dist"


def _get_agent_for_account(app: FastAPI, account_id: str):
    """Returns a cached per-account compiled LangGraph agent sharing heavy singletons."""
    with app.state.agent_cache_lock:
        agent = app.state.agent_cache.get(account_id)
        if agent is None:
            agent = create_conversational_support_agent(
                authorized_account_id=account_id,
                injection_shield=app.state.injection_shield,
                pii_masker=app.state.pii_masker,
                semantic_cache=app.state.semantic_cache,
                model_router=app.state.model_router,
                checkpointer=app.state.checkpointer,
                enable_reasoning=True,
            )
            app.state.agent_cache[account_id] = agent
        return agent


def _to_account_summary(account: dict[str, Any], action_guard: DeterministicActionGuard) -> AccountSummary:
    """Converts a DB account row into an AccountSummary with a masked API key."""
    return AccountSummary(
        account_id=account["account_id"],
        name=account["name"],
        email=account["email"],
        tier=account["tier"],
        balance_usd=float(account["balance_usd"]),
        masked_api_key=action_guard.mask_secret(account["active_api_key"]),
    )


def create_app(
    chat_db_path: Optional[Path] = None,
    checkpoint_db_path: Optional[Path] = None,
    semantic_cache: Optional[SemanticCache] = None,
    model_router: Optional[TieredModelRouter] = None,
    injection_shield: Optional[InjectionShield] = None,
    pii_masker: Optional[PresidioPIIMasker] = None,
    warmup_retriever: bool = True,
) -> FastAPI:
    """Creates and configures the FastAPI application with singleton lifespan management."""
    active_chat_db_path = Path(chat_db_path) if chat_db_path is not None else DEFAULT_CHAT_DB_PATH
    active_checkpoint_db_path = (
        Path(checkpoint_db_path)
        if checkpoint_db_path is not None
        else DEFAULT_CHECKPOINT_DB_PATH
    )

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI):
        db.init_db()
        with db.get_db_connection() as conn:
            count_row = conn.execute("SELECT COUNT(*) AS cnt FROM accounts").fetchone()
            if count_row is not None and int(count_row["cnt"]) == 0:
                seed()

        active_checkpoint_db_path.parent.mkdir(parents=True, exist_ok=True)
        exit_stack = contextlib.AsyncExitStack()
        checkpointer = await exit_stack.enter_async_context(
            AsyncSqliteSaver.from_conn_string(str(active_checkpoint_db_path))
        )

        app.state.pii_masker = pii_masker or PresidioPIIMasker()
        app.state.injection_shield = injection_shield or InjectionShield(threshold=0.05)
        app.state.action_guard = DeterministicActionGuard()
        app.state.semantic_cache = semantic_cache or SemanticCache()
        app.state.model_router = model_router or TieredModelRouter()
        app.state.chat_store = ChatHistoryStore(db_path=active_chat_db_path)
        app.state.checkpointer = checkpointer
        app.state.exit_stack = exit_stack
        app.state.agent_cache = {}
        app.state.agent_cache_lock = threading.Lock()

        if warmup_retriever:
            try:
                get_retriever()
            except Exception as exc:
                logger.warning("Policy retriever warmup skipped: %s", exc)

        try:
            yield
        finally:
            await exit_stack.aclose()
            try:
                app.state.semantic_cache.client.close()
            except Exception as exc:
                logger.warning("Failed to close semantic cache client: %s", exc)

    app = FastAPI(
        title="Customer Support & Account Operations Agent API",
        version="0.1.0",
        lifespan=lifespan,
    )

    @app.get("/api/health", response_model=HealthResponse)
    def health(request: Request) -> HealthResponse:
        sqlite_ok = False
        try:
            with db.get_db_connection() as conn:
                conn.execute("SELECT 1")
            sqlite_ok = True
        except Exception:
            sqlite_ok = False

        qdrant_ok = False
        try:
            cache: SemanticCache = request.app.state.semantic_cache
            qdrant_ok = bool(cache.client.collection_exists(cache.COLLECTION_NAME))
        except Exception:
            qdrant_ok = False

        providers_configured = [
            provider
            for provider, cfg in PROVIDER_MODELS.items()
            if os.getenv(cfg["api_key_env"])
        ]
        status = "ok" if sqlite_ok and qdrant_ok else "degraded"
        return HealthResponse(
            status=status,
            sqlite_ok=sqlite_ok,
            qdrant_ok=qdrant_ok,
            providers_configured=providers_configured,
        )

    @app.get("/api/accounts", response_model=list[AccountSummary])
    def list_accounts(request: Request) -> list[AccountSummary]:
        guard: DeterministicActionGuard = request.app.state.action_guard
        with db.get_db_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM accounts ORDER BY account_id ASC"
            ).fetchall()
        return [_to_account_summary(dict(row), guard) for row in rows]

    @app.post("/api/auth/login", response_model=LoginResponse)
    def login(req: LoginRequest, request: Request) -> LoginResponse:
        account = find_account_by_identifier(req.account_identifier)
        if account is None:
            raise HTTPException(status_code=404, detail="Account not found.")
        token = create_access_token(account["account_id"])
        summary = _to_account_summary(account, request.app.state.action_guard)
        return LoginResponse(access_token=token, account=summary)

    @app.get("/api/threads", response_model=list[ThreadSummary])
    def list_threads(
        request: Request,
        account_id: str = Depends(get_current_account_id),
    ) -> list[ThreadSummary]:
        store: ChatHistoryStore = request.app.state.chat_store
        return store.list_threads(account_id)

    @app.get("/api/threads/{thread_id}", response_model=ThreadDetailResponse)
    def get_thread(
        thread_id: str,
        request: Request,
        account_id: str = Depends(get_current_account_id),
    ) -> ThreadDetailResponse:
        store: ChatHistoryStore = request.app.state.chat_store
        try:
            detail = store.get_thread(thread_id, account_id)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

        if detail is None:
            raise HTTPException(status_code=404, detail="Thread not found.")
        return detail

    @app.delete("/api/threads/{thread_id}")
    async def delete_thread(
        thread_id: str,
        request: Request,
        account_id: str = Depends(get_current_account_id),
    ) -> dict[str, str]:
        store: ChatHistoryStore = request.app.state.chat_store
        try:
            deleted = store.delete_thread(thread_id, account_id)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

        if not deleted:
            raise HTTPException(status_code=404, detail="Thread not found.")

        checkpointer = getattr(request.app.state, "checkpointer", None)
        if checkpointer is not None and hasattr(checkpointer, "adelete_thread"):
            try:
                await checkpointer.adelete_thread(thread_id)
            except Exception as exc:
                logger.warning(
                    "Best-effort checkpointer cleanup failed for thread %s: %s",
                    thread_id,
                    exc,
                )

        return {"status": "deleted", "thread_id": thread_id}

    @app.post("/api/chat/stream")
    async def chat_stream(
        req: ChatStreamRequest,
        request: Request,
        account_id: str = Depends(get_current_account_id),
    ) -> StreamingResponse:
        thread_id = (req.thread_id or "").strip() or f"thread_{uuid.uuid4().hex[:12]}"
        shield: InjectionShield = request.app.state.injection_shield
        store: ChatHistoryStore = request.app.state.chat_store
        system_prompt_preview = get_sanitized_system_prompt(shield)

        try:
            store.ensure_thread(
                thread_id=thread_id,
                account_id=account_id,
                title=req.message[:60] or "New Chat",
                system_prompt_preview=system_prompt_preview,
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

        agent = _get_agent_for_account(request.app, account_id)
        prompt_preview = getattr(agent, "sanitized_system_prompt", system_prompt_preview)

        async def event_generator():
            t0 = time.perf_counter()
            canary_token = getattr(getattr(shield, "canary", None), "canary_token", None)
            sanitizer = TokenStreamSanitizer(canary_token=canary_token)

            thinking_parts: list[str] = []
            pending_tools_by_run_id: dict[str, dict[str, Any]] = {}
            pending_stateful_queue: list[dict[str, Any]] = []
            completed_tool_calls: list[dict[str, Any]] = []
            emitted_masked_count = 0
            final_emitted = False

            yield format_sse(
                "session:init",
                {
                    "thread_id": thread_id,
                    "system_prompt_preview": prompt_preview,
                },
            )

            try:
                async for event in agent.astream_events(
                    {"messages": [HumanMessage(content=req.message)]},
                    config={"configurable": {"thread_id": thread_id}},
                    version="v2",
                ):
                    event_type = event.get("event")
                    name = event.get("name", "")
                    metadata = event.get("metadata") or {}
                    data = event.get("data") or {}
                    run_id = str(event.get("run_id") or "")

                    if event_type == "on_chain_end" and name == "input_firewall":
                        output = data.get("output") or {}
                        sanitizer.update_vault(output.get("pii_vault"))
                        inspection = output.get("turn_inspection") or {}
                        blocked = bool(output.get("security_blocked", False))

                        yield format_sse(
                            "stage:security",
                            {
                                "turn_count": inspection.get("turn_count", 1),
                                "security_blocked": blocked,
                                "blocked_reason": output.get("blocked_reason", ""),
                                "injection_score": float(
                                    inspection.get("injection_score", 0.0)
                                ),
                                "pii_entities_masked": inspection.get(
                                    "pii_entities_masked", {}
                                ),
                                "masked_normalized_text": inspection.get(
                                    "masked_normalized_text", ""
                                ),
                                "sandboxed_llm_input": inspection.get(
                                    "sandboxed_llm_input", ""
                                ),
                            },
                        )

                        if blocked:
                            flushed = sanitizer.flush()
                            if flushed:
                                yield format_sse("token", {"text": flushed})

                            display_response = (
                                output.get("display_response")
                                or inspection.get("display_response")
                                or ""
                            )
                            telemetry = _build_telemetry(inspection, t0)
                            store.append_turn(
                                thread_id=thread_id,
                                account_id=account_id,
                                user_display=req.message,
                                assistant_display=display_response,
                                thinking="",
                                tool_calls=[],
                                turn_inspection=inspection,
                                telemetry=telemetry,
                                system_prompt_preview=prompt_preview,
                                pii_masker=request.app.state.pii_masker,
                            )
                            yield format_sse(
                                "message:final",
                                {
                                    "thread_id": thread_id,
                                    "display_response": display_response,
                                    "thinking": "",
                                    "tool_calls": [],
                                    "turn_inspection": inspection,
                                    "telemetry": telemetry,
                                },
                            )
                            final_emitted = True

                    elif event_type == "on_chain_end" and name == "cache_lookup":
                        output = data.get("output") or {}
                        inspection = output.get("turn_inspection") or {}
                        yield format_sse(
                            "stage:cache",
                            {
                                "cache_hit": bool(output.get("cache_hit", False)),
                                "cache_mode": output.get("cache_mode", ""),
                                "cache_similarity": float(
                                    output.get("cache_similarity", 0.0)
                                ),
                                "cache_latency_ms": float(
                                    output.get("cache_latency_ms", 0.0)
                                ),
                                "cached_reference_used": bool(
                                    inspection.get("cached_reference_used", False)
                                ),
                                "cached_reference_block": inspection.get(
                                    "cached_reference_block", ""
                                ),
                                "effective_llm_input": inspection.get(
                                    "effective_llm_input", ""
                                ),
                            },
                        )

                    elif event_type == "on_chain_end" and name == "model_router":
                        output = data.get("output") or {}
                        yield format_sse(
                            "stage:routing",
                            {
                                "selected_tier": output.get("selected_tier", ""),
                                "sticky_tier": output.get("sticky_tier", ""),
                                "selected_provider": output.get("selected_provider", ""),
                                "selected_model": output.get("selected_model", ""),
                                "routing_latency_ms": float(
                                    output.get("routing_latency_ms", 0.0)
                                ),
                                "decision_input_tokens": int(
                                    output.get("decision_input_tokens", 0)
                                ),
                                "routing_skipped_reason": output.get(
                                    "routing_skipped_reason", ""
                                ),
                            },
                        )

                    elif (
                        event_type == "on_chat_model_stream"
                        and metadata.get("langgraph_node") == "agent"
                    ):
                        chunk = data.get("chunk")
                        reasoning_text, answer_text = extract_reasoning_and_text_from_chunk(
                            chunk
                        )
                        if reasoning_text:
                            thinking_parts.append(reasoning_text)
                            yield format_sse("thinking", {"text": reasoning_text})

                        is_tool_call_chunk = bool(
                            getattr(chunk, "tool_calls", None)
                            or getattr(chunk, "tool_call_chunks", None)
                        )
                        if answer_text and not is_tool_call_chunk:
                            safe_token = sanitizer.feed(answer_text)
                            if safe_token:
                                yield format_sse("token", {"text": safe_token})

                    elif event_type == "on_tool_start":
                        tool_args = data.get("input", {})
                        tool_info = {
                            "run_id": run_id,
                            "tool": name,
                            "args": tool_args,
                        }
                        pending_tools_by_run_id[run_id] = tool_info
                        yield format_sse("tool:start", tool_info)

                    elif event_type == "on_tool_end":
                        tool_info = pending_tools_by_run_id.pop(
                            run_id,
                            {"run_id": run_id, "tool": name, "args": {}},
                        )
                        if name in STATEFUL_TOOL_NAMES:
                            pending_stateful_queue.append(tool_info)
                        else:
                            raw_out = data.get("output")
                            output_text = (
                                raw_out.content
                                if hasattr(raw_out, "content")
                                else str(raw_out or "")
                            )
                            record = {
                                "run_id": tool_info["run_id"],
                                "tool": name,
                                "args": tool_info["args"],
                                "output": output_text,
                                "masked_for_llm": False,
                            }
                            completed_tool_calls.append(record)
                            yield format_sse("tool:end", record)

                    elif event_type == "on_chain_end" and name == "tool_firewall":
                        output = data.get("output") or {}
                        sanitizer.update_vault(output.get("pii_vault"))
                        inspection = output.get("turn_inspection") or {}
                        masked_outputs = inspection.get("masked_tool_outputs") or []

                        for item in masked_outputs[emitted_masked_count:]:
                            tool_name = item.get("tool", "")
                            matched_info = _pop_matching_stateful_tool(
                                pending_stateful_queue, tool_name
                            )
                            record = {
                                "run_id": matched_info.get("run_id", ""),
                                "tool": tool_name,
                                "args": matched_info.get("args", {}),
                                "output": item.get("masked_output", ""),
                                "masked_for_llm": True,
                            }
                            completed_tool_calls.append(record)
                            yield format_sse("tool:end", record)

                        emitted_masked_count = len(masked_outputs)

                    elif event_type == "on_chain_end" and name == "output_firewall":
                        output = data.get("output") or {}
                        inspection = output.get("turn_inspection") or {}

                        flushed = sanitizer.flush()
                        if flushed:
                            yield format_sse("token", {"text": flushed})

                        display_response = (
                            output.get("display_response")
                            or inspection.get("display_response")
                            or ""
                        )
                        thinking = "".join(thinking_parts)
                        telemetry = _build_telemetry(inspection, t0)

                        store.append_turn(
                            thread_id=thread_id,
                            account_id=account_id,
                            user_display=req.message,
                            assistant_display=display_response,
                            thinking=thinking,
                            tool_calls=completed_tool_calls,
                            turn_inspection=inspection,
                            telemetry=telemetry,
                            system_prompt_preview=prompt_preview,
                            pii_masker=request.app.state.pii_masker,
                        )

                        yield format_sse(
                            "message:final",
                            {
                                "thread_id": thread_id,
                                "display_response": display_response,
                                "thinking": thinking,
                                "tool_calls": completed_tool_calls,
                                "turn_inspection": inspection,
                                "telemetry": telemetry,
                            },
                        )
                        final_emitted = True

                if not final_emitted:
                    flushed = sanitizer.flush()
                    if flushed:
                        yield format_sse("token", {"text": flushed})

                yield format_sse("done", {"thread_id": thread_id})
            except Exception as exc:
                logger.exception("Error while streaming chat response")
                yield format_sse("error", {"message": str(exc)})

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    if FRONTEND_DIST_DIR.is_dir():
        assets_dir = FRONTEND_DIST_DIR / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        @app.get("/", include_in_schema=False)
        def serve_index():
            return FileResponse(FRONTEND_DIST_DIR / "index.html")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            if full_path == "api" or full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Not Found")
            candidate = FRONTEND_DIST_DIR / full_path
            if candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(FRONTEND_DIST_DIR / "index.html")

    return app


def _pop_matching_stateful_tool(
    queue: list[dict[str, Any]], tool_name: str
) -> dict[str, Any]:
    """Pops the first pending stateful tool matching `tool_name` (or FIFO fallback)."""
    for idx, item in enumerate(queue):
        if item.get("tool") == tool_name:
            return queue.pop(idx)
    if queue:
        return queue.pop(0)
    return {"run_id": "", "tool": tool_name, "args": {}}


def _build_telemetry(inspection: dict[str, Any], t0: float) -> dict[str, Any]:
    """Builds a compact telemetry dictionary from a turn's inspection state."""
    return {
        "turn_count": int(inspection.get("turn_count") or 1),
        "selected_tier": inspection.get("selected_tier", ""),
        "selected_provider": inspection.get("selected_provider", ""),
        "selected_model": inspection.get("selected_model", ""),
        "cache_mode": inspection.get("cache_mode", ""),
        "cache_hit": inspection.get("cache_mode") == "DIRECT_HIT",
        "cache_similarity": float(inspection.get("cache_similarity") or 0.0),
        "cache_latency_ms": float(inspection.get("cache_latency_ms") or 0.0),
        "routing_latency_ms": float(inspection.get("routing_latency_ms") or 0.0),
        "decision_input_tokens": int(inspection.get("decision_input_tokens") or 0),
        "used_stateful_tools": bool(inspection.get("used_stateful_tools", False)),
        "canary_compromised": bool(inspection.get("canary_compromised", False)),
        "security_blocked": bool(inspection.get("security_blocked", False)),
        "total_latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }


app = create_app()
