# Observability Subsystem

Distributed tracing and telemetry for LangGraph agent runs, supporting both a zero-dependency local OpenTelemetry-style span tree tracer and optional Langfuse cloud/self-hosted logging.

## Key Files & Symbols

- [`native_tracer.py`](native_tracer.py) —
  - `Span`: dataclass tracking `span_id`, `trace_id`, `parent_span_id`, `duration_ms`, `input_tokens`, `output_tokens`, `metadata`, and `error`.
  - `NativeTracer`: manages nested `start_span(name, metadata)` context managers and renders an ASCII hierarchy via `print_trace_tree()`.
  - `NativeTracerCallback(BaseCallbackHandler)`: LangChain/LangGraph callback handler capturing `on_llm_start`/`on_llm_end` (extracting modern `usage_metadata` and legacy `token_usage`) and `on_tool_start`/`on_tool_end` spans.
- [`langfuse_tracer.py`](langfuse_tracer.py) —
  - `get_langfuse_callback() -> Optional[CallbackHandler]`: returns a configured `langfuse.langchain.CallbackHandler` when `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are present in `.env` (with optional `LANGFUSE_HOST`), or `None` if unconfigured.
- [`demo_native_trace.py`](demo_native_trace.py) — Standalone `demo()` script simulating nested `agent_reasoning` → `tool_search_billing_policy` → `cross_encoder_rerank` and `llm_final_synthesis` spans and printing the trace tree.

## Capstone Integration

- `run_demo.py`, `api/`, `optimization/benchmark_optimization.py`, and `evaluation/test_ci_regression.py` attach `NativeTracerCallback` (and `get_langfuse_callback()` when configured) to LangGraph `callbacks` for per-turn latency and token accounting.

## Running the Demo

```bash
python customer_support_account_operations_agent/observability/demo_native_trace.py
```

---
[← Back to Capstone README](../README.md)
