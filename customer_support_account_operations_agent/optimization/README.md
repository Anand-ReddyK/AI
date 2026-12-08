# Optimization Subsystem

Latency and token-cost optimization layer combining an isolated Qdrant semantic cache for static policy FAQs with a zero-output-token semantic model router that routes cache-miss queries between `FAST` and `REASONING` model tiers.

## Key Files & Symbols

- [`semantic_cache.py`](semantic_cache.py) — `SemanticCache`, `CacheLookupResult`: stores verified policy Q&A in an isolated Qdrant collection (`support_semantic_cache`, default storage `qdrant_semantic_cache/`) with cosine similarity matching (`similarity_threshold=0.80`), TTL expiration (`ttl_seconds=3600.0`), and `is_volatile_query()` bypasses for account IDs (`acc_*`), Presidio placeholders (`[PERSON_1]`, etc.), and stateful actions.
- [`model_router.py`](model_router.py) — `TieredModelRouter`, `TierModelSpec`, `RoutingDecision`: uses Google's Decisions API (`gemini-decision-1` via `get_decision_model()`) to classify cache-miss queries into `FAST` vs `REASONING` tiers with 0 output tokens, local regex bypass for simple greetings (`GREETING_PATTERN`), and fail-safe escalation to `REASONING` on low confidence (`< 0.70`) or API errors.
- [`benchmark_optimization.py`](benchmark_optimization.py) — Compares Checkpoint 7.3 (`hardened_support_agent`) vs Checkpoint 7.4 (`optimized_support_agent`) across a 30-query mixed workload (`BENCHMARK_WORKLOAD`) of greetings, cold/repeated FAQs, complex compliance questions, and volatile account lookups, saving JSON results to `benchmark_results/`.

## Capstone Integration

- `agents/optimized_support_agent.py` checks `SemanticCache.lookup()` after PII masking and injection screening; on a miss, `TieredModelRouter.route()` selects the `FAST` or `REASONING` LLM, and verified non-volatile answers are stored back into `SemanticCache`.
- `evaluation/test_ci_regression.py` uses `TieredModelRouter` and `SemanticCache` when evaluating `--agent optimized`.

## Running Tests & Benchmarks

```bash
# Unit & integration tests (mocked + optional live Decision API test)
pytest customer_support_account_operations_agent/optimization/tests/

# Run 30-query Checkpoint 7.3 vs 7.4 latency, token & cost benchmark
python customer_support_account_operations_agent/optimization/benchmark_optimization.py
```

---
[← Back to Capstone README](../README.md)
