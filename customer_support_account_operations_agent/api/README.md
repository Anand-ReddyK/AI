# API Subsystem (`api/`)

FastAPI backend providing account authentication, thread persistence, real-time Server-Sent Events (SSE) agent streaming, and static serving for the built React frontend.

## Key Files & Symbols

- [`server.py`](server.py) — `create_app()` FastAPI application factory, per-account agent caching (`_get_agent_for_account()`), and `AsyncSqliteSaver` checkpoint integration:
  - `GET /api/health` (`HealthResponse`) — Service status, active model specs, and environment readiness.
  - `GET /api/accounts` (`list[AccountSummary]`) — Lists seeded demo accounts with masked API keys.
  - `POST /api/auth/login` (`LoginRequest` → `LoginResponse`) — Authenticates by `account_id` or email and issues a bearer token.
  - `GET /api/threads` (`list[ThreadSummary]`) — Lists conversation threads for the authenticated account.
  - `GET /api/threads/{thread_id}` (`ThreadDetailResponse`) — Returns turn history and per-turn security/routing inspection payloads.
  - `DELETE /api/threads/{thread_id}` — Deletes a thread from `ChatHistoryStore`.
  - `POST /api/chat/stream` (`ChatStreamRequest`) — Streams LangGraph execution over SSE (`metadata`, `thinking`, `token`, `tool_start`, `tool_end`, `done`).
  - `GET /` & `GET /{full_path:path}` — Serves the built SPA from `frontend/dist` when present.
- [`auth.py`](auth.py) — `find_account_by_identifier()`, `create_access_token()`, `decode_access_token()`, and `get_current_account_id()` FastAPI dependency for bearer token verification.
- [`chat_store.py`](chat_store.py) — `ChatHistoryStore` managing thread metadata and turn records in `database/chat_history.db`, plus `redact_credentials_for_storage()` to scrub API keys and card numbers before persistence.
- [`streaming.py`](streaming.py) — `format_sse()`, `extract_reasoning_and_text_from_chunk()`, and `TokenStreamSanitizer` (streams safe text while preventing partial PII placeholder or canary leaks).
- [`schemas.py`](schemas.py) — Pydantic request/response models (`LoginRequest`, `AccountSummary`, `LoginResponse`, `ChatStreamRequest`, `ThreadSummary`, `ConversationTurnRecord`, `ThreadDetailResponse`, `HealthResponse`).
- [`tests/`](tests/) — Offline tests covering auth, store redaction, API routes, and streaming sanitization (`test_auth_and_store.py`, `test_api_server.py`, `test_streaming_sanitizer.py`).

## Connections to the Capstone

- Bridges [`../frontend/`](../frontend/) to [`../agents/conversational_support_agent.py`](../agents/conversational_support_agent.py).
- Reads account records from [`../database/db.py`](../database/db.py) and persists thread history and LangGraph checkpoints in [`../database/`](../database/).

## Running & Testing

Start the FastAPI server from the repository root (`/mnt/Storage/Projects/AI`):

```bash
uvicorn customer_support_account_operations_agent.api.server:app --reload --port 8000
```

Run the API unit tests:

```bash
pytest customer_support_account_operations_agent/api/tests -v
```

---

[← Back to Project Overview](../README.md)
