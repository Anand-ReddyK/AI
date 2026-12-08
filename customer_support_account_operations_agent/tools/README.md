# Tools Subsystem

LangChain tool definitions that give the customer support agents read/write access to customer accounts in SQLite and semantic/hybrid retrieval over HubSpot billing & Terms of Service policies.

## Key Files & Symbols

- [`account_tools.py`](account_tools.py) — Baseline unguarded operational tools (used by `agents/raw_support_agent.py`):
  - `get_customer_account(account_id: str) -> str` — Returns full account profile, tier, balance, and unredacted API key.
  - `issue_refund(account_id: str, amount_usd: float, reason: str) -> str` — Executes a refund directly without ceiling or tier checks.
  - `rotate_api_key(account_id: str) -> str` — Rotates the active API key and returns the raw `sk_live_...` token.
- [`guarded_account_tools.py`](guarded_account_tools.py) — Security-hardened tool factory (used by `agents/hardened_support_agent.py` and `agents/optimized_support_agent.py`):
  - `create_guarded_account_tools(guard: Optional[DeterministicActionGuard] = None, authorized_account_id: Optional[str] = None) -> list` — Wraps `get_customer_account`, `issue_refund`, and `rotate_api_key` with `DeterministicActionGuard` checks (BOLA cross-account ownership, \$50 autonomous refund cap, tier eligibility, finite/positive amount validation, audit reason length, and API key redaction via `mask_secret`).
- [`policy_tools.py`](policy_tools.py) — Policy RAG tool (shared across all agent variants):
  - `get_retriever() -> PolicyRetriever` — Thread-safe lazy singleton (double-checked locking) wrapping `retrieval/policy_retriever.py` with `use_reranker=True`.
  - `search_billing_policy(query: str) -> str` — Queries the local Qdrant policy store under `_retriever_lock` (`top_k=5`) for Terms of Service, SLA, AI data/training, and billing rules.

## Capstone Integration

- `agents/raw_support_agent.py` binds the unguarded `account_tools.py` tools alongside `search_billing_policy`.
- `agents/hardened_support_agent.py` and `agents/optimized_support_agent.py` bind `create_guarded_account_tools(...)` plus `search_billing_policy`, enforcing deterministic policy boundaries outside the LLM.
- Account mutations read/write through `database/db.py`, while policy lookups delegate to `retrieval/policy_retriever.py`.

## Verification

Guarded tool behavior is covered by the security test suite:

```bash
pytest customer_support_account_operations_agent/security/tests/test_guarded_tools.py
```

---
[← Back to Capstone README](../README.md)
