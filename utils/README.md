# Shared Utilities (`utils/`)

Shared LLM provider configuration, unified chat/decision model factories with automatic failover, and execution telemetry used across Weeks 4–8 modules.

## Learning Progression Fit

- **Weeks 4–8 Infrastructure**: Eliminates duplicated client setup across `evaluation/`, `agents/multi_agent_system/`, `mcp_servers/`, and Week 7–8 capstone modules by centralizing provider selection (`AI_PROVIDER`), model routing (`PROVIDER_MODELS`), and latency/token accounting (`ExecutionMetrics`).

## Key Files & Symbols

- [`config.py`](./config.py)
  - `ProviderName`: `Literal["google", "groq", "opencode"]`
  - `SUPPORTED_PROVIDERS`: Tuple of supported provider names.
  - `PROVIDER_MODELS`: Model presets (`fast`, `reasoning`, `eval`, `decision`, `base_url`, `api_key_env`) for `google`, `groq`, and `opencode`.
- [`llm_provider.py`](./llm_provider.py)
  - `DEFAULT_PROVIDER`: Reads `AI_PROVIDER` from environment (defaults to `"google"`).
  - `get_chat_model(model_name=None, temperature=0.0, provider=DEFAULT_PROVIDER, **kwargs)` (aliased as `get_eval_llm`): Returns a unified LangChain `ChatModel` (`ChatGoogleGenerativeAI`, `ChatGroq`, or `ChatOpenAI`).
  - `get_decision_model()`: Returns a `google.genai.Client` configured on `v1beta`.
  - `extract_text_from_response(response)`: Normalizes string or block-list responses across providers.
  - `chat_completion(...)`: Multi-turn completion helper with automatic fallback from `groq` to `google` on errors.
- [`metrics.py`](./metrics.py)
  - `ExecutionMetrics`: Dataclass tracking `llm_calls`, `input_tokens`, `output_tokens`, `start_time`, and `end_time`, with properties `totak_tokens` *(note exact attribute spelling)* and `latency_seconds`, plus `record_call()`, `finalize()`, and `print_summary()`.

## Prerequisites

- **Environment variables** (in `.env` or shell):
  - `AI_PROVIDER`: `"google"` (default), `"groq"`, or `"opencode"`.
  - Matching API key: `GOOGLE_API_KEY`, `GROQ_API_KEY`, or `OPENCODE_API_KEY`.

## How to Run

Smoke-test the provider factory and automatic fallback from the repository root:

```bash
python utils/llm_provider.py
```

---

[← Back to Root README](../README.md)
