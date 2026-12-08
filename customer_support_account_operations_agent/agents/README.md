# Agents Subsystem (`agents/`)

LangGraph agent implementations and typed state definitions across the project's milestones, progressing from the unhardened baseline to the multi-turn conversational production pipeline.

## Key Files & Symbols

- [`state.py`](state.py) — Typed LangGraph state schemas:
  - `SupportAgantState`: Minimal `messages`-only state for the raw baseline.
  - `HardenedSupportState`: Adds `pii_vault`, `security_blocked`, and `blocked_reason`.
  - `OptimizedSupportState`: Adds semantic cache telemetry (`normalized_query`, `cache_hit`, `cache_similarity`, `cache_latency_ms`), model routing metadata (`selected_tier`, `selected_provider`, `selected_model`, `routing_latency_ms`, `decision_input_tokens`), and `used_stateful_tools`.
  - `ConversationalSupportState`: Multi-turn state adding `turn_count`, `sticky_tier`, `cache_mode`, `cached_reference`, `routing_skipped_reason`, `display_response`, and `turn_inspection` (for the UI Security & LLM Payload Inspector).
- [`raw_support_agent.py`](raw_support_agent.py) — `create_raw_support_agent()`: Milestone 7.0 unhardened baseline agent without PII masking, injection defense, or deterministic RBAC guards.
- [`hardened_support_agent.py`](hardened_support_agent.py) — `create_hardened_support_agent()`: Milestone 7.3 security-hardened agent integrating `PresidioPIIMasker`, `InjectionShield`, and `DeterministicActionGuard`.
- [`optimized_support_agent.py`](optimized_support_agent.py) — `create_optimized_support_agent()`: Milestone 7.4/7.5 single-turn optimized agent adding `SemanticCache` and `TieredModelRouter`.
- [`conversational_support_agent.py`](conversational_support_agent.py) — `create_conversational_support_agent()`, `get_sanitized_system_prompt()`, `mask_canary_in_system_prompt()`: Milestone 8.1 7-node multi-turn LangGraph pipeline (`input_firewall` → `cache_lookup` → `model_router` → `agent` ↔ `tools` → `tool_firewall` → `output_firewall`) with checkpointer support (`MemorySaver` or `AsyncSqliteSaver`), sticky `REASONING` tier locking, and optional reasoning token extraction.
- [`conversational_helpers.py`](conversational_helpers.py) — Multi-turn helpers including `clone_masker_with_vault()`, `get_current_turn_messages()`, `did_current_turn_use_stateful_tools()`, `format_conversation_context()`, and `build_cached_reference_block()`.
- [`tests/`](tests/) — Offline unit tests (`test_conversational_agent.py`, `test_conversational_helpers.py`).

## Connections to the Capstone

- Consumes security primitives from [`../security/`](../security/), caching and routing from [`../optimization/`](../optimization/), and tools from [`../tools/`](../tools/).
- `create_conversational_support_agent()` is instantiated per account by [`../api/server.py`](../api/server.py) with `AsyncSqliteSaver` backed by [`../database/checkpoints.db`](../database/checkpoints.db).
- `create_raw_support_agent()` and `create_optimized_support_agent()` are invoked by [`../run_demo.py`](../run_demo.py) and [`../evaluation/test_ci_regression.py`](../evaluation/test_ci_regression.py).

## Running & Testing

Run the offline agent unit tests from the repository root (`/mnt/Storage/Projects/AI`):

```bash
pytest customer_support_account_operations_agent/agents/tests -v
```

---

[← Back to Project Overview](../README.md)
