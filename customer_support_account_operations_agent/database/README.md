# Database Subsystem (`database/`)

SQLite persistence layer for customer accounts, immutable refund/API-key audit logs, conversational thread history, and LangGraph multi-turn checkpoints.

## Key Files & Symbols

- [`db.py`](db.py) — SQLite schema and data access helpers targeting `support_accounts.db`:
  - `get_db_connection()` — Opens a `sqlite3.Connection` with `sqlite3.Row` enabled.
  - `init_db()` — Creates the `accounts` (`account_id`, `name`, `email`, `tier`, `balance_usd`, `active_api_key`, `created_at`) and `audit_log` (`id`, `account_id`, `action`, `amount_usd`, `details`, `timestamp`) tables.
  - `get_account_by_id(account_id)` — Fetches a single account dictionary.
  - `execute_refund(account_id, amount_usd, reason)` — Credits `balance_usd` and appends a `REFUND_ISSUED` row to `audit_log`.
  - `update_api_key(account_id, new_key)` — Rotates `active_api_key` and logs the change.
  - `get_recent_audit_log(limit)` — Retrieves recent audit entries.
- [`seed_data.py`](seed_data.py) — `seed()` and `SAMPLE_ACCOUNTS` populating three demo accounts across tiers:
  - `acc_free_101` (`Free`, `$0.00`)
  - `acc_pro_202` (`Pro`, `$240.00`)
  - `acc_enterprise_303` (`Enterprise`, `$5,400.00`)
- Runtime SQLite databases:
  - `support_accounts.db` — Customer accounts and audit log.
  - `chat_history.db` — Thread and turn history managed by [`../api/chat_store.py`](../api/chat_store.py).
  - `checkpoints.db` — LangGraph `AsyncSqliteSaver` state checkpoints used by [`../api/server.py`](../api/server.py).

## Connections to the Capstone

- [`../tools/account_tools.py`](../tools/account_tools.py) and [`../tools/guarded_account_tools.py`](../tools/guarded_account_tools.py) read and mutate `support_accounts.db` via `db.py` (with `DeterministicActionGuard` enforcing ownership and refund caps in hardened/capstone modes).
- [`../api/auth.py`](../api/auth.py), [`../api/chat_store.py`](../api/chat_store.py), and [`../api/server.py`](../api/server.py) use `db.py`, `chat_history.db`, and `checkpoints.db` for authentication, UI history, and multi-turn state persistence.

## Running & Seeding

Initialize `support_accounts.db` and seed the 3 demo accounts from the repository root (`/mnt/Storage/Projects/AI`):

```bash
python -m customer_support_account_operations_agent.database.seed_data
```

---

[← Back to Project Overview](../README.md)
