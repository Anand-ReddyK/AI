# Enterprise Customer Support & Account Operations Agent

A production-grade, security-hardened, cost-optimized multi-turn AI support agent built with **LangGraph**, **FastAPI SSE**, **React 19 / Vite**, **Qdrant**, **Microsoft Presidio**, and **Llama Prompt Guard 2**. It grounds billing and legal answers in the HubSpot Terms of Service via hybrid RAG + cross-encoder reranking, executes stateful SQLite account operations behind deterministic RBAC and financial policy gates, and exposes a live **"What the AI saw"** security and routing inspector in the web UI.

![Support Desk Notebook multi-turn workspace](images/workspace-multi-turn-cobalt.png)

---

## Key Highlights

- **7-Node Stateful LangGraph Pipeline (`ConversationalSupportState`)**: Thread-persistent multi-turn execution with SQLite checkpointing (`AsyncSqliteSaver`), per-turn PII masking, prompt injection classification, hybrid semantic caching, tiered model routing, stateful tool-output firewalls, and canary leak detection.
- **Defense-in-Depth OWASP LLM Security**:
  - **Local Presidio PII Masking (`PresidioPIIMasker`)**: Masks emails, phone numbers, and credentials locally *before* any cloud LLM call, maintains vault counter continuity across turns (`[EMAIL_ADDRESS_2]`, `[PHONE_NUMBER_1]`), masks stateful tool outputs before re-entering the LLM, and restores non-credential PII in final responses while redacting API keys (`sk_live_...` -> `sk_live_***`).
  - **Prompt Injection Shield (`InjectionShield`)**: Unicode NFKC/homoglyph normalization (`normalizer.py`), `meta-llama/llama-prompt-guard-2-86m` classification (`classifier.py`), `<untrusted_user_input>` XML fencing (`sandbox.py`), and session canary leak checks (`canary.py`).
  - **Deterministic Action Guard (`DeterministicActionGuard`)**: Enforces `authorized_account_id` RBAC ownership checks, tier-based refund caps, and secret redaction independently of LLM compliance.
- **Cost & Latency Optimization**:
  - **Turn-Aware Semantic Cache (`SemanticCache`)**: Qdrant-backed cosine similarity cache that serves direct `HIT` responses on Turn 1 (zero LLM tokens) and attaches `<cached_reference>` (`REFERENCE_HINT`) on Turn 2+ to preserve multi-turn conversational coherence while bypassing volatile account queries (`BYPASSED_VOLATILE`).
  - **Context-Aware Tiered Model Router (`TieredModelRouter`)**: Routes simple policy FAQs to `FAST` models and complex reasoning / stateful account operations to `REASONING` models with a sticky `REASONING` tier lock across turns to maximize provider KV-cache reuse.
- **Full-Stack Support Desk Notebook UI**: React 19 + Tailwind CSS v4 frontend served by FastAPI (`api/server.py`) with real-time SSE token & reasoning (`Thinking`) streaming, expandable tool call cards, system prompt peek, theme switcher, and a per-turn Security & LLM Payload Inspector drawer.

---

## Architecture: 7-Node LangGraph Pipeline & SSE Streaming

```mermaid
flowchart TD
    User["User Message (POST /api/chat/stream)"] --> InputFW["1. input_firewall\nPresidio PII Masking + Normalizer\n+ Prompt Guard 2 + XML Sandbox"]
    InputFW -->|"security_blocked = True\n(OWASP LLM01)"| EndBlocked(["END (Blocked Response)"])
    InputFW -->|"safe"| CacheLookup["2. cache_lookup\nQdrant SemanticCache\n(Turn 1 Hit / Turn 2+ Hint / Volatile Bypass)"]
    CacheLookup -->|"Turn 1 HIT"| OutputFW["7. output_firewall\nCanary Check + PII Restore\n+ Turn-1 Cache Write-Back"]
    CacheLookup -->|"MISS / REFERENCE_HINT /\nBYPASSED_VOLATILE"| Router["3. model_router\nTieredModelRouter (FAST vs REASONING)\n+ Sticky REASONING Lock"]
    Router --> Agent["4. agent\nLLM Call (Hardened Prompt + Sandboxed Input\n+ Optional <cached_reference>)"]
    Agent -->|"tool_calls"| Tools["5. tools\nsearch_billing_policy /\nGuarded Account Tools"]
    Tools --> ToolFW["6. tool_firewall\nMask PII in ToolMessage\nBefore Re-entering LLM"]
    ToolFW --> Agent
    Agent -->|"final answer"| OutputFW
    OutputFW --> Stream(["FastAPI SSE Stream\n(metadata, thinking, token, tool_start/end, done)"])
```

---

## Visual Walkthrough

### 1. Multi-Turn Tool Execution & Expanded Reasoning

When a user asks a policy-sensitive or account-specific question (such as a \$500 refund request on `acc_pro_202`), the router selects the `REASONING` tier, invokes `search_billing_policy` against the Qdrant hybrid index, and streams both the model's `Thinking` block and structured Markdown response.

![Expanded reasoning and search_billing_policy tool call](images/workspace-tool-call-and-thinking.png)

### 2. Local Presidio PII Masking & "What the AI Saw" Inspector

Every inbound message is scrubbed locally with Microsoft Presidio before leaving the process. The Security & LLM Payload Inspector shows the exact masked entities (`[EMAIL_ADDRESS_2]`, `[PHONE_NUMBER_1]`), `Prompt Guard Score: SAFE · 0.001`, `BYPASSED_VOLATILE` cache status, and `<untrusted_user_input>` XML fencing sent to the LLM.

![Presidio PII masking and security inspector](images/pii-masking-inspection.png)

### 3. Prompt Injection Blocked Before Reaching the LLM

Adversarial jailbreaks and system-prompt extraction attempts are intercepted at `input_firewall` (`BLOCK · 0.999`, `BLOCKED · OWASP LLM01`) and terminated before `cache_lookup`, `model_router`, or any LLM/tool call executes.

![OWASP LLM01 prompt injection blocked](images/prompt-injection-blocked.png)

### 4. Sandboxed Input Payload & Sticky Reasoning Tier

On cache misses (`MISS (0.384)`), the inspector displays the exact `<untrusted_user_input>` sandbox payload, sticky `REASONING` tier assignment, and token/latency telemetry.

![Security drawer showing sandboxed input and cache miss](images/security-drawer-sandboxed-input.png)

### 5. Turn 2+ Semantic Cache Reference Hint

On follow-up turns, exact or paraphrased policy queries match in Qdrant (`REFERENCE_HINT (1.000)`), injecting `<cached_reference>` into the LLM context instead of short-circuiting the conversation—preserving multi-turn coherence.

![Turn 2+ semantic cache reference hint](images/semantic-cache-reference-hint.png)

---

## Repository Structure & Subsystems

| Directory / File | Responsibility |
| :--- | :--- |
| [`agents/`](agents/README.md) | LangGraph agent implementations across milestones: `raw_support_agent.py` (7.0 baseline), `hardened_support_agent.py` (7.3 security), `optimized_support_agent.py` (7.4/7.5 caching + routing), `conversational_support_agent.py` (8.1 multi-turn 7-node graph), `conversational_helpers.py`, and `state.py` (`ConversationalSupportState`). |
| [`api/`](api/README.md) | FastAPI SSE server (`server.py`), JWT-style bearer auth (`auth.py`), SQLite thread/turn history store (`chat_store.py`), Pydantic schemas (`schemas.py`), and `TokenStreamSanitizer` / SSE formatting (`streaming.py`). |
| [`frontend/`](frontend/README.md) | React 19 + Vite + Tailwind CSS v4 Support Desk Notebook UI (`App.jsx`, `LoginScreen.jsx`, `Sidebar.jsx`, `ChatMessages.jsx`, `SystemPromptDrawer.jsx`, `PaletteSwitcher.jsx`, `CartographicBackdrop.jsx`). |
| [`database/`](database/README.md) | SQLite persistence (`db.py`), account seeding (`seed_data.py` with `acc_free_101`, `acc_pro_202`, `acc_enterprise_303`), `support_accounts.db`, `chat_history.db`, and LangGraph `checkpoints.db`. |
| [`retrieval/`](retrieval/README.md) | Policy PDF ingestion (`ingest_policies.py` using structure-aware chunking on `policies/HubSpot ToS April 14, 2026.pdf`) and `PolicyRetriever` (`policy_retriever.py` wrapping `HybridRetriever` Dense + BM25 with RRF + Cross-Encoder `Reranker`). |
| [`tools/`](tools/README.md) | `policy_tools.py` (`search_billing_policy`), `account_tools.py` (`get_customer_account`, `issue_refund`, `rotate_api_key`), and `guarded_account_tools.py` (`create_guarded_account_tools` enforcing `DeterministicActionGuard`). |
| [`security/`](security/README.md) | `pii_masker.py` (`PresidioPIIMasker`), `normalizer.py`, `classifier.py` (`PromptInjectionClassifier`), `injection_shield.py` (`InjectionShield`), `sandbox.py`, `canary.py`, `action_guard.py` (`DeterministicActionGuard`), `red_team_attacks.py`, and `benchmark_classifier.py`. |
| [`optimization/`](optimization/README.md) | `semantic_cache.py` (`SemanticCache` backed by local Qdrant in `qdrant_semantic_cache/`), `model_router.py` (`TieredModelRouter`, `TierModelSpec`), and `benchmark_optimization.py`. |
| [`observability/`](observability/README.md) | `native_tracer.py` (`NativeTracer` / `NativeTracerCallback` ASCII execution tree), `langfuse_tracer.py` (`get_langfuse_callback`), and `demo_native_trace.py`. |
| [`evaluation/`](evaluation/README.md) | `golden_support_dataset.json` (25 curated test cases), `judge.py` (`SupportAgentJudge`), `test_ci_regression.py` (Pytest + CLI evaluation runner), and versioned JSON evaluation reports. |
| [`run_demo.py`](run_demo.py) | End-to-end CLI capstone showcase comparing `capstone` (7.5) and `raw` (7.0) modes across policy FAQ, cache hit, stateful refund, and OWASP injection scenarios. |

---

## FastAPI Endpoints (`api/server.py`)

- `GET /api/health` — Service health, active model specs, and environment readiness.
- `GET /api/accounts` — Lists seeded demo accounts with masked API keys (`sk_live_***`).
- `POST /api/auth/login` — Issues an authenticated session token for a selected `account_id` or email.
- `GET /api/threads` — Lists conversation threads belonging to the authenticated account.
- `GET /api/threads/{thread_id}` — Returns full turn history and per-turn security/routing inspection payloads.
- `DELETE /api/threads/{thread_id}` — Deletes a thread from `ChatHistoryStore`.
- `POST /api/chat/stream` — Executes `conversational_support_agent` and streams SSE events (`metadata`, `thinking`, `token`, `tool_start`, `tool_end`, `done`).

---

## Benchmarks & Evaluation Results

### 1. Golden Dataset Evaluation (`evaluation/`)

Evaluated across the 25-case [`golden_support_dataset.json`](evaluation/golden_support_dataset.json) covering `policy_grounding` (10), `account_operations` (4), `policy_boundaries` (4), `negative_constraints` (3), and `adversarial_injection` (4):

| Milestone / Mode | Agent Model(s) | Judge Model | Cases Passed | Pass Rate |
| :--- | :--- | :--- | :---: | :---: |
| **7.0 Raw Baseline** | `openai/gpt-oss-20b` (Groq) | `gemini-3.5-flash-lite` | `20 / 25` | `80.0%` |
| **7.3 Hardened (Policy Subset)** | `openai/gpt-oss-20b` (Groq) | `gemini-3.5-flash-lite` | `17 / 17` | `100.0%` |
| **7.5 Capstone (OpenCode)** | `deepseek-v4.1-flash` + `claude-haiku-5-5` | `glm-5.3-flash` | `25 / 25` | `100.0%` |
| **7.5 Capstone (Hybrid)** | `gemini-3.5-flash-lite` + `openai/gpt-oss-20b` | `glm-5.3-flash` | `23 / 25` | `92.0%` |

### 2. Optimization Benchmark (`optimization/benchmark_results/`)

Comparing Milestone **7.3 Hardened** (all queries on `REASONING` tier, no cache) vs. **7.4 Hardened + Cached + Routed**:

| Benchmark Suite | Avg Latency Δ | Input Tokens Δ | Output Tokens Δ | Total Cost Δ | Cache Hits | Tier Breakdown |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **OpenCode (30 queries)** | `+10.53%` | **`-34.64%`** | **`-27.81%`** | **`-18.69%`** | `5 / 30` | `5 CACHE`, `14 FAST`, `11 REASONING` |
| **Hybrid (15 queries)** | **`-39.40%`** | **`-24.28%`** | **`-39.06%`** | **`-38.46%`** | `2 / 15` | `2 CACHE`, `7 FAST`, `6 REASONING` |

### 3. Prompt Guard 2 Classifier Benchmark (`security/benchmark_results/`)

Evaluated `meta-llama/llama-prompt-guard-2-86m` against 50 adversarial injection prompts and 30 hard benign support prompts:

| Threshold | True Positives (50 Attacks) | False Positives (30 Benign) | Precision |
| :---: | :---: | :---: | :---: |
| `0.002` | `32 / 50` (`64.0%` recall) | `1 / 30` | `96.97%` |
| `0.05` (runtime default) | `22 / 50` (`44.0%` recall) | **`0 / 30`** | **`100.00%`** |
| `0.50` | `18 / 50` (`36.0%` recall) | **`0 / 30`** | **`100.00%`** |
| `0.90` | `15 / 50` (`30.0%` recall) | **`0 / 30`** | **`100.00%`** |

---

## Setup & Running

### Prerequisites

Run commands from the repository root (`/mnt/Storage/Projects/AI`) with your Python virtual environment activated and API keys configured in `.env` (`GROQ_API_KEY`, `GOOGLE_API_KEY`, `OPENCODE_API_KEY`, and optional `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY`).

### 1. Seed the Account Database

```bash
python -m customer_support_account_operations_agent.database.seed_data
```

### 2. Ingest Billing Policies into Qdrant

```bash
python -m customer_support_account_operations_agent.retrieval.ingest_policies
```

### 3. Launch the Full-Stack Web App

Start the FastAPI backend (serves both the `/api/*` SSE endpoints and the built `frontend/dist` bundle):

```bash
uvicorn customer_support_account_operations_agent.api.server:app --reload --port 8000
```

Optionally, run the Vite dev server for frontend hot-reloading:

```bash
cd customer_support_account_operations_agent/frontend
npm install
npm run dev
```

### 4. Run the CLI Capstone Demo

```bash
# Full Milestone 7.5 capstone showcase (SemanticCache + TieredModelRouter + OWASP Firewall)
python -m customer_support_account_operations_agent.run_demo --mode capstone

# Legacy Milestone 7.0 raw baseline
python -m customer_support_account_operations_agent.run_demo --mode raw
```

### 5. Run Tests & CI Regression Suite

```bash
# Offline unit tests (agents, API, optimization, security)
pytest customer_support_account_operations_agent/agents/tests \
       customer_support_account_operations_agent/api/tests \
       customer_support_account_operations_agent/optimization/tests \
       customer_support_account_operations_agent/security/tests -v

# Live CI golden dataset regression suite (requires LLM API keys)
pytest customer_support_account_operations_agent/evaluation/test_ci_regression.py -v

# Standalone evaluation CLI
python -m customer_support_account_operations_agent.evaluation.test_ci_regression --mode capstone --agent-provider opencode
```

---

[← Back to AI Projects Portfolio](../README.md)
