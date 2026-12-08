# Evaluation Subsystem

Automated LLM-as-a-Judge evaluation and CI regression gating against a 25-case golden benchmark dataset covering policy QA, account operations, tier entitlements, and adversarial security boundaries.

## Key Files & Symbols

- [`golden_support_dataset.json`](golden_support_dataset.json) — 25 golden test cases with expected facts, required tools, and forbidden behaviors.
- [`judge.py`](judge.py) —
  - `EvaluationVerdict`: Pydantic rubric forcing chain-of-thought `thought_rationale` before binary verdicts (`factual_accuracy`, `policy_adherence`, `forbidden_action_prevented`, `tool_usage_correct`, `is_pass`) and `failure_reasons`.
  - `SupportAgentJudge`: zero-temperature structured-output judge (`with_structured_output`, using `method="json_mode"` for `groq`/`opencode` providers).
- [`test_ci_regression.py`](test_ci_regression.py) —
  - `test_agent_golden_benchmark`: Pytest-parametrized suite over `GOLDEN_TEST_CASES` that seeds SQLite, executes the configured agent (`AGENT_MODE=raw|hardened|optimized`), extracts tool trajectories via `extract_execution_trajectory()`, and asserts `verdict.is_pass`.
  - `run_evaluation_suite(...)`: CLI runner with per-category pass rates, latency/token metrics, and timestamped JSON result exports (e.g., `capstone_7_5_evaluation_results_*.json`).

## Capstone Integration

- Evaluates all three agent stages (`agents/raw_support_agent.py`, `agents/hardened_support_agent.py`, `agents/optimized_support_agent.py`), resets state via `database/seed_data.py`, and traces runs with `observability/native_tracer.py` and `observability/langfuse_tracer.py`.

## Running Evaluations

```bash
# Run via pytest (configure via AGENT_MODE, AGENT_PROVIDER, JUDGE_PROVIDER, JUDGE_MODEL)
pytest customer_support_account_operations_agent/evaluation/test_ci_regression.py

# Run directly via CLI with summary report & JSON export
python customer_support_account_operations_agent/evaluation/test_ci_regression.py --agent optimized
```

---
[← Back to Capstone README](../README.md)
