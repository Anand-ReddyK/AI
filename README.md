# Applied AI Engineering Portfolio

A structured, 8-week progression from foundational LLM scripting and RAG pipelines to a production-hardened, multi-turn agentic system—culminating in the **Customer Support & Account Operations Agent** capstone.

---

## Capstone Showcase: Customer Support & Account Operations Agent

> **Directory:** [`customer_support_account_operations_agent/`](customer_support_account_operations_agent/README.md)

The flagship project of this repository is a full-stack, security-hardened **Customer Support & Account Operations Agent** built on a 7-node LangGraph state machine, FastAPI Server-Sent Events (SSE) backend, and a React 19 SPA. It handles multi-turn account operations, policy-grounded RAG over HubSpot Terms of Service, deterministic RBAC/tool-call enforcement, PII masking, prompt-injection defense, and turn-aware semantic caching.

For the full subsystem breakdown, configuration details, and additional screenshots, see [`customer_support_account_operations_agent/README.md`](customer_support_account_operations_agent/README.md).

### UI Screenshots

| Multi-Turn Workspace | PII Masking Inspection |
| :---: | :---: |
| ![Multi-turn workspace](customer_support_account_operations_agent/images/workspace-multi-turn-cobalt.png) | ![PII masking inspection](customer_support_account_operations_agent/images/pii-masking-inspection.png) |
| **Prompt Injection Blocked** | **Semantic Cache Reference Hint** |
| ![Prompt injection blocked](customer_support_account_operations_agent/images/prompt-injection-blocked.png) | ![Semantic cache reference hint](customer_support_account_operations_agent/images/semantic-cache-reference-hint.png) |

---

## Architecture

```mermaid
flowchart LR
    UI["React 19 SPA"] -->|"HTTP / SSE"| API["FastAPI SSE Backend (api/server.py)"]
    API --> Graph

    subgraph Graph["7-Node LangGraph: ConversationalSupportAgent"]
        direction LR
        IF["input_firewall"] --> CL["cache_lookup"]
        CL --> MR["model_router"]
        MR --> AG["agent"]
        AG <-->|"Tool Calls"| TL["tools"]
        TL --> TF["tool_firewall"]
        TF --> AG
        AG --> OF["output_firewall"]
    end

    TL <--> DB[("SQLite")]
    TL <--> VDB[("Local Qdrant")]
    CL <--> VDB
```

---

## Engineering Highlights & Verified Metrics

### Security & Guardrails (OWASP LLM Top 10)
- **LLM01 (Prompt Injection):** `InjectionShield` combining deterministic heuristics with a Prompt Guard 2 classifier before agent execution.
- **LLM02 / LLM06 (Sensitive Information Disclosure):** `PresidioPIIMasker` for bidirectional PII detection/redaction and `CanaryTokenGuard` for system-prompt/exfiltration detection.
- **LLM05 / LLM08 (Improper Output & Excessive Agency):** `DeterministicActionGuard` enforcing strict RBAC, account-ownership checks, and parameter validation at the `tool_firewall` boundary.

### Latency, Token & Cost Optimization
- **Turn-Aware `SemanticCache`:** Serves a **Direct Hit** on Turn 1 for semantically equivalent queries, and injects a **`REFERENCE_HINT`** on Turn 2+ to preserve multi-turn conversational coherence without stale overrides.
- **`TieredModelRouter`:** Routes simple/classification turns via `gemini-decision-1` and preserves **sticky `REASONING` KV-cache** affinity across multi-step tool-calling turns.

### Verified Evaluation & Benchmark Results
- **Golden Eval Progression:**
  - **Raw 7.0:** `20/25 (80.0%)`
  - **Hardened 7.3:** `17/17 (100.0%)`
  - **Capstone 7.5:** `25/25 (100.0%)` (OpenCode) / `23/25 (92.0%)` (Hybrid)
- **Optimization Benchmarks:**
  - **OpenCode (30-query):** `-34.64%` input tokens, `-27.81%` output tokens, `-18.69%` cost
  - **Hybrid (15-query):** `-39.40%` avg latency, `-24.28%` input tokens, `-39.06%` output tokens, `-38.46%` cost
- **Prompt Guard 2 Classifier:** `100.00%` Precision, `0/30` false positives on benign prompts

---

## Prerequisites

- **Python 3.12+** (tested with `venv`)
- **Node.js 22+ & `npm`** (only needed if modifying/rebuilding the React frontend; `frontend/dist/` is pre-built)
- **spaCy model `en_core_web_sm`:**
  ```bash
  python -m spacy download en_core_web_sm
  ```
- **API keys in `.env`** (copy from `.env.example`):
  - **Required for default hybrid mode:** `GOOGLE_API_KEY`, `GROQ_API_KEY`
  - **Optional:** `OPENCODE_API_KEY`, `JWT_SECRET_KEY`, `QDRANT_URL` / `QDRANT_API_KEY`, `LANGFUSE_*`

---

## How to Run the Project

### 1. Quickstart Setup

```bash
git clone <repo-url>
cd AI
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
cp .env.example .env
# Edit .env to add your GOOGLE_API_KEY and GROQ_API_KEY
```

### 2. Seed SQLite Database & Ingest Policy Documents

```bash
python customer_support_account_operations_agent/database/seed_data.py
python customer_support_account_operations_agent/retrieval/ingest_policies.py
```

### 3. Launch the Full-Stack Web App

```bash
uvicorn customer_support_account_operations_agent.api.server:app --reload --port 8000
```

Open **`http://127.0.0.1:8000`** in your browser.

*(Optional)* If actively developing the React frontend, run the Vite dev server in a second terminal:

```bash
npm --prefix customer_support_account_operations_agent/frontend run dev
```

### 4. Run the CLI Demo

```bash
python customer_support_account_operations_agent/run_demo.py --mode capstone --profile hybrid
```

### 5. Run the Test Suite

```bash
pytest customer_support_account_operations_agent/agents/tests customer_support_account_operations_agent/api/tests customer_support_account_operations_agent/optimization/tests/test_semantic_cache.py customer_support_account_operations_agent/security/tests -k "not live"
```

---

## Repository Map (Weeks 1–8 Progression)

| Stage / Folder | Focus Area | Documentation |
| :--- | :--- | :--- |
| **Week 1 — Basic LLM** | Foundational LLM calls, prompting, and structured outputs | [`basic_llm/README.md`](basic_llm/README.md) |
| **Week 1–2 — Resume Score** | Applied structured-output scoring & evaluation workflow | [`resume_score/README.md`](resume_score/README.md) |
| **Week 2 — RAG** | Core Retrieval-Augmented Generation pipeline | [`rag/README.md`](rag/README.md) |
| **Week 2–3 — Vector DB RAG** | Persistent vector storage & retrieval with Qdrant | [`vector_db_rag/README.md`](vector_db_rag/README.md) |
| **Week 3 — Chunking Comparison Lab** | Benchmarking chunking strategies and retrieval quality | [`chunking_comparison_lab/README.md`](chunking_comparison_lab/README.md) |
| **Week 4 — Hybrid RAG** | Dense + sparse retrieval and fusion ranking | [`hybrid_rag/README.md`](hybrid_rag/README.md) |
| **Week 4–5 — Pre-Retrieval** | Query rewriting, expansion, and routing before retrieval | [`pre_retrieval/README.md`](pre_retrieval/README.md) |
| **Week 5 — Evaluation** | Automated RAG and LLM evaluation harnesses | [`evaluation/README.md`](evaluation/README.md) |
| **Week 6 — Agents** | Tool-using agents, planning loops, and state graphs | [`agents/README.md`](agents/README.md) |
| **Week 6–7 — MCP Servers** | Model Context Protocol servers and tool integrations | [`mcp_servers/README.md`](mcp_servers/README.md) |
| **Shared — Utils** | Reusable helpers, clients, and shared utilities | [`utils/README.md`](utils/README.md) |
| **Reference — Study** | Notes, experiments, and study materials | [`study/README.md`](study/README.md) |
| **Weeks 7–8 — Capstone** | Production Customer Support & Account Operations Agent | [`customer_support_account_operations_agent/README.md`](customer_support_account_operations_agent/README.md) |
