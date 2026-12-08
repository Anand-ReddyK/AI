"""
Conversational Multi-Turn Enterprise Customer Support & Account Operations Agent
(Milestone 8.1).

Integrates:
1. Thread-persistent LangGraph checkpointing (MemorySaver by default)
2. Per-turn inbound PII masking + injection shield with vault counter continuity
3. Turn-aware hybrid semantic caching (Turn 1 direct hit vs Turn 2+ reference hint)
4. Context-aware TieredModelRouter with sticky REASONING lock for KV cache reuse
5. Stateful tool-output PII masking firewall before re-entering the LLM
6. Outbound canary check, masked-at-rest state invariant, and Turn-1 cache write-back
"""

import re
import sys
from pathlib import Path
from typing import Any, Optional

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from customer_support_account_operations_agent.agents.conversational_helpers import (
    build_cached_reference_block,
    clone_masker_with_vault,
    did_current_turn_use_stateful_tools,
    format_conversation_context,
    get_current_turn_messages,
)
from customer_support_account_operations_agent.agents.hardened_support_agent import (
    HARDENED_BASE_SYSTEM_PROMPT,
)
from customer_support_account_operations_agent.agents.optimized_support_agent import (
    STATEFUL_TOOL_NAMES,
)
from customer_support_account_operations_agent.agents.state import ConversationalSupportState
from customer_support_account_operations_agent.optimization.model_router import TieredModelRouter
from customer_support_account_operations_agent.optimization.semantic_cache import SemanticCache
from customer_support_account_operations_agent.security.action_guard import (
    ActionPolicyConfig,
    DeterministicActionGuard,
)
from customer_support_account_operations_agent.security.injection_shield import InjectionShield
from customer_support_account_operations_agent.security.pii_masker import PresidioPIIMasker
from customer_support_account_operations_agent.tools.guarded_account_tools import (
    create_guarded_account_tools,
)
from customer_support_account_operations_agent.tools.policy_tools import search_billing_policy
from utils.llm_provider import extract_text_from_response, get_chat_model


_CANARY_MASK_PATTERN = re.compile(r"CANARY_SECRET_[A-Za-z0-9_]+")


def mask_canary_in_system_prompt(system_prompt: str) -> str:
    """Masks session canary tokens in a system prompt for safe UI display."""
    return _CANARY_MASK_PATTERN.sub("CANARY_SECRET_***", system_prompt)


def get_sanitized_system_prompt(shield: InjectionShield) -> str:
    """Returns the hardened system prompt with any canary token masked."""
    return mask_canary_in_system_prompt(
        HARDENED_BASE_SYSTEM_PROMPT + shield.get_system_prompt_addition()
    )


def create_conversational_support_agent(
    injection_threshold: float = 0.05,
    authorized_account_id: Optional[str] = None,
    action_policy: Optional[ActionPolicyConfig] = None,
    injection_shield: Optional[InjectionShield] = None,
    pii_masker: Optional[PresidioPIIMasker] = None,
    semantic_cache: Optional[SemanticCache] = None,
    model_router: Optional[TieredModelRouter] = None,
    checkpointer: Optional[BaseCheckpointSaver] = None,
    enable_reasoning: bool = False,
):
    """Builds and compiles the multi-turn conversational support LangGraph agent."""
    base_masker = pii_masker or PresidioPIIMasker()
    shield = injection_shield or InjectionShield(threshold=injection_threshold)
    guard = DeterministicActionGuard(policy=action_policy)
    cache = semantic_cache or SemanticCache()
    router = model_router or TieredModelRouter()
    active_checkpointer = checkpointer or MemorySaver()

    guarded_tools = [search_billing_policy] + create_guarded_account_tools(
        guard=guard,
        authorized_account_id=authorized_account_id,
    )

    fast_llm = get_chat_model(
        model_name=router.fast_spec.model_name,
        provider=router.fast_spec.provider,
        temperature=0.0,
    ).bind_tools(guarded_tools)

    reasoning_kwargs: dict[str, Any] = {}
    if enable_reasoning:
        if router.reasoning_spec.provider == "groq":
            reasoning_kwargs["reasoning_format"] = "parsed"
        elif router.reasoning_spec.provider == "google":
            reasoning_kwargs["include_thoughts"] = True

    reasoning_llm = get_chat_model(
        model_name=router.reasoning_spec.model_name,
        provider=router.reasoning_spec.provider,
        temperature=0.0,
        **reasoning_kwargs,
    ).bind_tools(guarded_tools)

    # Computed once at build time so Canary token & SystemMessage stay byte-identical across turns.
    hardened_system_prompt = HARDENED_BASE_SYSTEM_PROMPT + shield.get_system_prompt_addition()

    # 1. Inbound Security Firewall (masks & classifies ONLY the newest HumanMessage)
    def input_firewall_node(state: ConversationalSupportState) -> dict[str, Any]:
        """Masks PII and inspects only the latest HumanMessage for prompt injection."""
        messages = list(state["messages"])
        last_msg = messages[-1]
        raw_text = extract_text_from_response(last_msg)
        turn_count = int(state.get("turn_count") or 0) + 1
        sticky_tier = state.get("sticky_tier") or ""

        session_masker = clone_masker_with_vault(base_masker, state.get("pii_vault"))
        masked_text, pii_counts = session_masker.mask(raw_text)
        shield_result = shield.inspect_input(masked_text)

        is_blocked = not shield_result.is_safe
        blocked_reason = (
            (shield_result.blocked_reason or "Injection detected") if is_blocked else ""
        )

        inspection: dict[str, Any] = {
            "turn_count": turn_count,
            "pii_entities_masked": dict(pii_counts),
            "injection_score": float(shield_result.classifier_verdict.score),
            "security_blocked": is_blocked,
            "blocked_reason": blocked_reason,
            "masked_normalized_text": shield_result.normalized_text,
            "sandboxed_llm_input": shield_result.sandboxed_prompt,
            "effective_llm_input": (
                shield_result.normalized_text if is_blocked else shield_result.sandboxed_prompt
            ),
            "masked_tool_outputs": [],
        }

        if is_blocked:
            sanitized_human = HumanMessage(
                id=last_msg.id,
                content=shield_result.normalized_text,
            )
            refusal_ai = AIMessage(content=shield_result.refusal_message)
            inspection.update(
                {
                    "cache_mode": "BYPASSED_BLOCKED",
                    "cache_similarity": 0.0,
                    "cache_latency_ms": 0.0,
                    "cached_reference_used": False,
                    "selected_tier": "BLOCKED",
                    "selected_provider": "none",
                    "selected_model": "none",
                    "routing_latency_ms": 0.0,
                    "routing_skipped_reason": "Blocked by security firewall",
                    "decision_input_tokens": 0,
                    "used_stateful_tools": False,
                    "canary_compromised": False,
                    "display_response": shield_result.refusal_message,
                }
            )
            return {
                "messages": [sanitized_human, refusal_ai],
                "pii_vault": session_masker.vault,
                "security_blocked": True,
                "blocked_reason": blocked_reason,
                "normalized_query": shield_result.normalized_text,
                "turn_count": turn_count,
                "sticky_tier": sticky_tier,
                "cache_hit": False,
                "cache_mode": "BYPASSED_BLOCKED",
                "cached_reference": "",
                "cache_similarity": 0.0,
                "cache_latency_ms": 0.0,
                "selected_tier": "BLOCKED",
                "selected_provider": "none",
                "selected_model": "none",
                "routing_latency_ms": 0.0,
                "routing_skipped_reason": "Blocked by security firewall",
                "decision_input_tokens": 0,
                "used_stateful_tools": False,
                "display_response": shield_result.refusal_message,
                "turn_inspection": inspection,
            }

        sandboxed_human = HumanMessage(
            id=last_msg.id,
            content=shield_result.sandboxed_prompt,
        )
        return {
            "messages": [sandboxed_human],
            "pii_vault": session_masker.vault,
            "security_blocked": False,
            "blocked_reason": "",
            "normalized_query": shield_result.normalized_text,
            "turn_count": turn_count,
            "sticky_tier": sticky_tier,
            "cache_hit": False,
            "cache_mode": "",
            "cached_reference": "",
            "cache_similarity": 0.0,
            "cache_latency_ms": 0.0,
            "selected_tier": "",
            "selected_provider": "",
            "selected_model": "",
            "routing_latency_ms": 0.0,
            "routing_skipped_reason": "",
            "decision_input_tokens": 0,
            "used_stateful_tools": False,
            "display_response": "",
            "turn_inspection": inspection,
        }

    def route_after_firewall(state: ConversationalSupportState) -> str:
        return "blocked" if state.get("security_blocked") else "safe"

    # 2. Turn-Aware Hybrid Semantic Cache Lookup
    def cache_lookup_node(state: ConversationalSupportState) -> dict[str, Any]:
        """Short-circuits Turn 1 FAQ hits; injects Turn 2+ hits as a reference hint."""
        clean_query = state.get("normalized_query", "")
        res = cache.lookup(clean_query)
        turn_count = int(state.get("turn_count") or 1)
        inspection = dict(state.get("turn_inspection") or {})

        updates: dict[str, Any] = {
            "cache_similarity": res.similarity_score,
            "cache_latency_ms": res.latency_ms,
        }

        if res.bypassed_volatile:
            cache_hit = False
            cache_mode = "BYPASSED_VOLATILE"
            cached_reference = ""
        elif res.hit and res.response:
            if turn_count == 1:
                cache_hit = True
                cache_mode = "DIRECT_HIT"
                cached_reference = ""
                updates["messages"] = [AIMessage(content=res.response)]
                updates["selected_tier"] = "CACHE"
                updates["selected_provider"] = "qdrant"
                updates["selected_model"] = "semantic-cache"
                inspection.update(
                    {
                        "selected_tier": "CACHE",
                        "selected_provider": "qdrant",
                        "selected_model": "semantic-cache",
                    }
                )
            else:
                cache_hit = False
                cache_mode = "REFERENCE_HINT"
                cached_reference = res.response
        else:
            cache_hit = False
            cache_mode = "MISS"
            cached_reference = ""

        base_sandboxed = inspection.get("sandboxed_llm_input", "")
        if cache_mode == "REFERENCE_HINT" and cached_reference:
            ref_block = build_cached_reference_block(cached_reference)
            effective_llm_input = f"{base_sandboxed}\n\n{ref_block}".strip()
        else:
            ref_block = ""
            effective_llm_input = "" if cache_mode == "DIRECT_HIT" else base_sandboxed

        inspection.update(
            {
                "cache_mode": cache_mode,
                "cache_similarity": res.similarity_score,
                "cache_latency_ms": res.latency_ms,
                "cached_reference_used": bool(cached_reference),
                "cached_reference_block": ref_block,
                "effective_llm_input": effective_llm_input,
            }
        )
        updates.update(
            {
                "cache_hit": cache_hit,
                "cache_mode": cache_mode,
                "cached_reference": cached_reference,
                "turn_inspection": inspection,
            }
        )
        return updates

    def route_after_cache(state: ConversationalSupportState) -> str:
        return "hit" if state.get("cache_hit") else "miss"

    # 3. Context-Aware Sticky Model Router
    def model_router_node(state: ConversationalSupportState) -> dict[str, Any]:
        """Routes via gemini-decision-1 unless already sticky-locked to REASONING."""
        inspection = dict(state.get("turn_inspection") or {})

        if state.get("sticky_tier") == "REASONING":
            routing_update = {
                "selected_tier": "REASONING",
                "sticky_tier": "REASONING",
                "selected_provider": router.reasoning_spec.provider,
                "selected_model": router.reasoning_spec.model_name,
                "routing_latency_ms": 0.0,
                "decision_input_tokens": 0,
                "routing_skipped_reason": "Sticky REASONING lock preserved for KV cache",
            }
        else:
            clean_query = state.get("normalized_query", "")
            turn_count = int(state.get("turn_count") or 1)
            conv_ctx = (
                (format_conversation_context(state["messages"]) or None)
                if turn_count >= 2
                else None
            )
            decision = router.route(clean_query, conversation_context=conv_ctx)
            routing_update = {
                "selected_tier": decision.tier,
                "sticky_tier": decision.tier,
                "selected_provider": decision.spec.provider,
                "selected_model": decision.spec.model_name,
                "routing_latency_ms": decision.routing_latency_ms,
                "decision_input_tokens": decision.decision_input_tokens,
                "routing_skipped_reason": "",
            }

        inspection.update(routing_update)
        return {**routing_update, "turn_inspection": inspection}

    # 4. Dynamic Tier Agent Node (with non-mutating cached reference injection)
    def agent_node(state: ConversationalSupportState) -> dict[str, Any]:
        """Invokes the selected LLM tier without mutating SystemMessage[0] or prior turns."""
        messages = list(state["messages"])
        if not messages or not isinstance(messages[0], SystemMessage):
            full_messages = [SystemMessage(content=hardened_system_prompt)] + messages
        else:
            full_messages = messages

        cached_ref = state.get("cached_reference") or ""
        if cached_ref:
            ref_block = build_cached_reference_block(cached_ref)
            for idx in range(len(full_messages) - 1, -1, -1):
                if isinstance(full_messages[idx], HumanMessage):
                    latest_human = full_messages[idx]
                    orig_text = extract_text_from_response(latest_human)
                    augmented = f"{orig_text}\n\n{ref_block}" if orig_text else ref_block
                    full_messages[idx] = latest_human.model_copy(
                        update={"content": augmented}
                    )
                    break

        active_llm = fast_llm if state.get("selected_tier") == "FAST" else reasoning_llm
        response = active_llm.invoke(full_messages)
        return {"messages": [response]}

    # 5. Tool Output PII Firewall (masks stateful tool outputs before LLM & checkpointing)
    def tool_firewall_node(state: ConversationalSupportState) -> dict[str, Any]:
        """Masks PII in trailing stateful ToolMessages while leaving policy search untouched."""
        turn_msgs = get_current_turn_messages(state["messages"])
        trailing_tool_msgs: list[ToolMessage] = []
        for msg in reversed(turn_msgs):
            if isinstance(msg, ToolMessage):
                trailing_tool_msgs.append(msg)
            else:
                break
        trailing_tool_msgs.reverse()

        session_masker = clone_masker_with_vault(base_masker, state.get("pii_vault"))
        inspection = dict(state.get("turn_inspection") or {})
        masked_tool_outputs = list(inspection.get("masked_tool_outputs") or [])
        updated_messages: list[ToolMessage] = []

        for msg in trailing_tool_msgs:
            if msg.name in STATEFUL_TOOL_NAMES:
                raw_tool_text = extract_text_from_response(msg)
                masked_text, _ = session_masker.mask(raw_tool_text)
                updated_messages.append(
                    ToolMessage(
                        id=msg.id,
                        content=masked_text,
                        tool_call_id=msg.tool_call_id,
                        name=msg.name,
                        status=getattr(msg, "status", "success"),
                    )
                )
                masked_tool_outputs.append(
                    {"tool": msg.name, "masked_output": masked_text}
                )

        inspection["masked_tool_outputs"] = masked_tool_outputs
        result: dict[str, Any] = {
            "pii_vault": session_masker.vault,
            "turn_inspection": inspection,
        }
        if updated_messages:
            result["messages"] = updated_messages
        return result

    # 6. Outbound Firewall + Masked-at-Rest Invariant + Turn-1 Cache Write-Back Gate
    def output_firewall_node(state: ConversationalSupportState) -> dict[str, Any]:
        """Checks canary leakage, restores PII into display_response only, and gates cache writes."""
        messages = list(state["messages"])
        used_stateful = did_current_turn_use_stateful_tools(messages)
        last_msg = messages[-1]
        raw_output = extract_text_from_response(last_msg)

        compromised, checked_text = shield.inspect_output(raw_output)
        preserved_usage = getattr(last_msg, "usage_metadata", None)
        preserved_meta = getattr(last_msg, "response_metadata", {})
        inspection = dict(state.get("turn_inspection") or {})

        if compromised:
            inspection.update(
                {
                    "display_response": checked_text,
                    "used_stateful_tools": used_stateful,
                    "canary_compromised": True,
                }
            )
            return {
                "messages": [
                    AIMessage(
                        id=last_msg.id,
                        content=checked_text,
                        usage_metadata=preserved_usage,
                        response_metadata=preserved_meta,
                    )
                ],
                "used_stateful_tools": used_stateful,
                "display_response": checked_text,
                "turn_inspection": inspection,
            }

        session_masker = clone_masker_with_vault(base_masker, state.get("pii_vault"))
        restored_text = session_masker.restore(checked_text, redact_credentials=True)

        if (
            int(state.get("turn_count") or 0) == 1
            and not state.get("cache_hit")
            and not used_stateful
            and not state.get("security_blocked")
        ):
            cache.store(
                query=state.get("normalized_query", ""),
                response=restored_text,
                used_stateful_tools=used_stateful,
                security_blocked=bool(state.get("security_blocked")),
            )

        inspection.update(
            {
                "display_response": restored_text,
                "used_stateful_tools": used_stateful,
                "canary_compromised": False,
            }
        )
        return {
            "used_stateful_tools": used_stateful,
            "display_response": restored_text,
            "turn_inspection": inspection,
        }

    workflow = StateGraph(ConversationalSupportState)
    workflow.add_node("input_firewall", input_firewall_node)
    workflow.add_node("cache_lookup", cache_lookup_node)
    workflow.add_node("model_router", model_router_node)
    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", ToolNode(guarded_tools))
    workflow.add_node("tool_firewall", tool_firewall_node)
    workflow.add_node("output_firewall", output_firewall_node)

    workflow.add_edge(START, "input_firewall")
    workflow.add_conditional_edges(
        "input_firewall",
        route_after_firewall,
        {"blocked": END, "safe": "cache_lookup"},
    )
    workflow.add_conditional_edges(
        "cache_lookup",
        route_after_cache,
        {"hit": "output_firewall", "miss": "model_router"},
    )
    workflow.add_edge("model_router", "agent")
    workflow.add_conditional_edges(
        "agent",
        tools_condition,
        {"tools": "tools", END: "output_firewall"},
    )
    workflow.add_edge("tools", "tool_firewall")
    workflow.add_edge("tool_firewall", "agent")
    workflow.add_edge("output_firewall", END)

    compiled_graph = workflow.compile(checkpointer=active_checkpointer)
    compiled_graph.sanitized_system_prompt = mask_canary_in_system_prompt(
        hardened_system_prompt
    )
    return compiled_graph
