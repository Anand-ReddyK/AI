# Proposed Week 8 Execution Roadmap: Conversational Agent, FastAPI Streaming UI & Portfolio Polish

Welcome to Week 8: **Full-Stack Conversational Streaming, Security Transparency & Portfolio Packaging**.

In Week 7, we built and hardened the **Enterprise Customer Support & Account Operations Agent** (`customer_support_account_operations_agent/`)—layering Langfuse distributed tracing (7.1), LLM-as-a-Judge CI regression gating (7.2), an OWASP LLM Top 10 security perimeter with local Presidio PII masking + Prompt Guard 2 + deterministic `ActionGuard` (7.3), and a Qdrant `SemanticCache` + `gemini-decision-1` tiered model router (7.4/7.5).

However, the Milestone 7.5 agent still has **three critical gaps** between a CLI benchmark script and a **resume-grade, full-stack AI product**:
1. **Single-Turn Only**: It compiles without a LangGraph checkpointer, re-routes every message independently (destroying multi-turn prefix KV caches), and short-circuits cache hits directly to `END` (which breaks Turn 2+ conversational context).
2. **Terminal-Only & Opaque Security**: There is no FastAPI streaming backend or web chat UI, and an external reviewer/interviewer cannot visually verify that PII (`[CREDIT_CARD_1]`, `[API_KEY_1]`) was stripped *before* reaching the cloud LLM.
3. **Unorganized Portfolio Surface**: The root `README.md` contains a single line (`# AI`), `requirements.txt` is missing Week 7–8 dependencies, and the foundational Weeks 1–6 labs lack per-folder documentation explaining how earlier components (like `hybrid_rag/`) feed into the capstone.

> **Scope Note (Deliberate Exclusion of Fine-Tuning):** Per industry reality (most production support/RAG teams ship prompt + retrieval + guardrail architectures rather than maintaining custom model weights), Week 8 stops at a polished **Conversational Agent + FastAPI SSE Streaming Backend + Security-Transparent Frontend + Complete Documentation**, rather than detouring into LoRA fine-tuning.

---

## Week 8 Execution Architecture (3 Milestones)

```mermaid
flowchart TD
    subgraph M8_1["Milestone 8.1: Conversational Multi-Turn Upgrade"]
        Conv["Checkpointed LangGraph Threading\n+ Sticky KV-Cache Routing\n+ Turn-Aware Semantic Cache (Turn 1 vs Turn 2+)\n+ Per-Turn Security Audit Snapshot"]
    end

    subgraph M8_2["Milestone 8.2: FastAPI SSE Streaming + Frontend UI"]
        API["FastAPI Lifespan + SSE Endpoint (/api/chat/stream)\n+ Thread & Account Switcher APIs"]
        UI["Chat Frontend\n(Live Streaming, Tool Badges, & Per-Message\n'Stripped LLM Payload' Security Inspector)"]
        API <--> UI
    end

    subgraph M8_3["Milestone 8.3: Portfolio Polish & Documentation"]
        Docs["Capstone-First Root README.md\n+ Per-Folder Module READMEs\n+ Dependency & Hygiene Cleanup"]
    end

    M8_1 --> M8_2 --> M8_3
```

---

## Milestone 8.1: Conversational Multi-Turn Support Agent (`customer_support_account_operations_agent/`)

Upgrade `optimized_support_agent.py` from a stateless single-turn runner into a **thread-persistent, KV-cache-aware conversational agent** without weakening any security or policy guarantee.

### The Problem (Why Milestone 7.5 Breaks in Multi-Turn Chat):
1. **No Thread Persistence**: `workflow.compile()` has no checkpointer, so `messages`, `pii_vault`, and active tier state vanish after each `invoke()`.
2. **Per-Turn Routing Causes KV-Cache Thrashing**: Calling `gemini-decision-1` on every turn and switching `REASONING` $\to$ `FAST` mid-conversation invalidates the provider's prefix KV cache, forcing a full cold prefill over the entire accumulated chat history while adding unnecessary router latency.
3. **Direct Cache Exit & Write-Back Break Turn 2+**:
   - *Turn 2+ Direct Hit Failure*: Returning a cached Turn-1 FAQ verbatim when the user asks *"Does that apply to Pro too?"* ignores prior context.
   - *Turn 2+ Cache Poisoning*: Caching a context-dependent Turn-2 answer under Turn 2's phrasing leaks stale/wrong assumptions to future unrelated users.
4. **Latent Multi-Turn Security & KV-Cache Bugs in Milestone 7.5**:
   - `output_firewall_node` overwrites `AIMessage` in `state["messages"]` with PII-*restored* text (turning `[PERSON_1]` back into `"Alice Smith"`), which would leak restored PII back to the LLM on Turn 2+.
   - `get_customer_account` returns customer `Name` and `Email` inside `ToolMessage` without Presidio masking.
   - Re-masking historical messages on the fly per turn wastes compute and risks placeholder/text drift that invalidates the entire **KV-cache prefix**.
   - `output_firewall_node` currently scans *all* `state["messages"]` for `STATEFUL_TOOL_NAMES`; in multi-turn chat, a stateful lookup on Turn 1 permanently flags Turn 2+ as stateful.
   - `_clone_masker_with_fresh_vault` (imported by Milestone 7.5 from `hardened_support_agent.py`) resets `session_masker.counters = {}`, which risks overwriting `[EMAIL_ADDRESS_1]` from Turn 1 when a second email appears on Turn 2.
   - Generating a fresh `CanaryTokenGuard` secret per turn would mutate `SystemMessage` at index 0 every turn, busting prompt/prefix caching.

### The Solution (Conversational Invariants & Optimization Boundaries):

#### 1. LangGraph Checkpointing & Session-Pinned State (`ConversationalSupportState`)
- Compile the graph with a persistent checkpointer (`SqliteSaver` backed by SQLite, or `MemorySaver` in unit tests) keyed by `thread_id`.
- Track `turn_count`, `sticky_tier` (`"" | "FAST" | "REASONING"`), `session_canary`, `display_response`, and a structured `turn_inspection` payload for the UI.
- Implement a local multi-turn vault-cloning helper in the new conversational agent (seeding `counters` from existing `pii_vault` keys) rather than modifying `hardened_support_agent.py`, and inspect only messages generated *after the latest `HumanMessage`* in `output_firewall_node`.
- Pin the `CanaryTokenGuard` token once per thread so `SystemMessage` remains byte-identical across all turns (preserving provider prompt/KV caching).

#### 2. Monotonic Sticky Routing (When to Stop Routing)
```mermaid
flowchart TD
    Turn["Incoming Turn"] --> CheckSticky{"sticky_tier == 'REASONING'?"}
    CheckSticky -- "YES" --> SkipRouter["Skip gemini-decision-1 (0ms, $0)\nKeep REASONING + Warm KV Cache"]
    CheckSticky -- "NO (Turn 1 or currently FAST)" --> Route["Run TieredModelRouter\n(with conversation_context on Turn 2+)"]
    Route -- "FAST" --> KeepFast["Run FAST Tier\n(sticky_tier = 'FAST')"]
    Route -- "REASONING" --> Latch["Latch sticky_tier = 'REASONING'\nNever downgrade in this thread"]
```
- **Rule**: Escalate `FAST` $\to$ `REASONING` if needed, **never** downgrade `REASONING` $\to$ `FAST` within the same conversation. Once latched to `REASONING`, stop invoking `gemini-decision-1` for the rest of the thread.

#### 3. Turn-Aware Semantic Cache Policy (When to Lookup, Hint, or Skip)
Optimization hits a natural ceiling in multi-turn conversations because turns depend on thread state. Handle Turn 1 and Turn 2+ explicitly:

| Turn | Semantic Cache Lookup | On Hit Behavior | Cache Write-Back |
| :--- | :--- | :--- | :--- |
| **Turn 1** (`turn_count == 1`, non-volatile) | **Yes** | **Direct Exit** (`output_firewall` $\to$ `END`) in `<15 ms`, `$0.00` LLM cost | **Yes** (only if unblocked, non-volatile, and zero stateful tools used) |
| **Turn 2+** (`turn_count >= 2`, non-volatile) | **Optional Reference Lookup** | **Cache-as-Context Hint (RAG Bypass)**: Do *not* short-circuit. Inject `<cached_reference>` into the active LLM call instructing it to use/adapt the verified answer *if* relevant to the thread, or ignore it and call tools | **Never** (prevents polluting global cache with context-dependent Turn 2+ answers) |
| **Any Volatile Turn** (`acc_...`, PII tokens, balance/refund/key queries) | **Bypass** | Normal agent + guarded tool execution | **Never** |

- **Why this bottleneck is real**: On Turn 2+, you cannot achieve `$0.00` LLM cost or `<15 ms` TTFT because the LLM still needs to synthesize against conversation history. However, `<cached_reference>` injection still saves the expensive **Hybrid BM25 + Cross-Encoder Reranker** tool round-trip when a user asks a new standalone policy question mid-conversation.

#### 4. Masked-at-Rest History & Dual-Channel Output (Zero Turn 2+ Leaks + Stable KV Prefixes)
Every message stored inside LangGraph `state["messages"]` (and persisted in SQLite checkpoints) is masked **once** at entry and kept **byte-immutable** in masked form across all future turns—never re-masked on the fly:
- **User Messages (`HumanMessage`)**: Masked and `<untrusted_user_input>`-sandboxed once in `input_firewall_node`, overwriting the raw message in `state["messages"]` by `id`. Prior user turns are never re-processed.
- **Tool Outputs (`ToolMessage`)**: Add a `tool_firewall_node` right after `ToolNode` that runs `PresidioPIIMasker` **only on stateful account tool outputs** (`get_customer_account`, `issue_refund`, `rotate_api_key`), masking customer `Name` and `Email` once by `ToolMessage.id` before returning to `agent_node`. (`search_billing_policy` is skipped so public HubSpot ToS proper nouns are never mis-tagged.)
- **Assistant Messages (`AIMessage`) — Dual-Channel Output**: Keep `AIMessage` in `state["messages"]` in its **masked placeholder form** (only modifying on Canary leak detection) so the full `System + Human + AI + Tool` prefix sent to the LLM remains stable for **KV-cache hits** and never leaks restored PII on Turn 2+. Write the PII-restored, credential-redacted text to `display_response` (and `turn_inspection`) for UI streaming and thread history rendering.

#### 5. Security & Policy Continuity + Inspection Snapshot
- **Unchanged Security Perimeter**: Every single turn (Turn 1 and Turn 2+) passes through `PresidioPIIMasker` $\to$ `TextNormalizer` $\to$ `PromptInjectionClassifier` $\to$ `DelimiterSandbox` (`<untrusted_user_input>`) $\to$ `ActionGuard` $\to$ `CanaryTokenGuard` $\to$ PII restoration (`display_response`).
- **Classifier Scope (New Incoming Message Only)**: Call `PromptInjectionClassifier` (`meta-llama/llama-prompt-guard-2-86m`) **only on the latest normalized `HumanMessage`**, never on the full multi-turn history or policy `ToolMessage`s. Sending old turns + long ToS chunks dilutes injection signals, risks truncating the newest prompt, and breaks the single-turn `0.05` calibration; multi-turn split/crescendo persuasion is mitigated structurally by `<untrusted_user_input>` sandboxing, `CanaryTokenGuard`, and deterministic `ActionGuard` rules.
- **UI Audit Snapshot (`turn_inspection`)**: Record per turn:
  - `masked_normalized_text` (local PII stripped, before XML wrapping)
  - `sandboxed_llm_input` (exact `<untrusted_user_input>` payload transmitted to the LLM)
  - `masked_tool_outputs` (sanitized account `ToolMessage` payloads sent to the LLM)
  - `display_response` (final PII-restored, credential-redacted answer shown to the user)
  - `pii_entities_masked` (entity type counts only, never raw secrets)
  - `injection_score`, `security_blocked`, `blocked_reason`
  - `cache_mode` (`DIRECT_HIT | REFERENCE_HINT | MISS | BYPASSED_BLOCKED | BYPASSED_VOLATILE`), `cache_similarity`, `cache_latency_ms`
  - `selected_tier`, `sticky_tier`, `routing_skipped_reason`, `selected_model`, `routing_latency_ms`

### Hands-on Task:
1. Update [`agents/state.py`](file:///mnt/Storage/Projects/AI/customer_support_account_operations_agent/agents/state.py) with `ConversationalSupportState` (adding `turn_count`, `sticky_tier`, `session_canary`, `cache_mode`, `cached_reference`, `display_response`, and `turn_inspection`).
2. Leave `hardened_support_agent.py` (Milestone 7.3) and `optimized_support_agent.py` (Milestone 7.5) untouched as frozen checkpoints, and create `agents/conversational_support_agent.py` with:
   - A multi-turn vault-cloning helper that seeds `counters` from existing `pii_vault` keys.
   - `tool_firewall_node` for one-time masking of stateful account `ToolMessage`s, plus dual-channel `output_firewall_node` keeping `state["messages"]` masked at rest while emitting restored `display_response`.
   - `SqliteSaver` / checkpointer support, monotonic sticky routing, Turn 1 vs. Turn 2+ cache logic, current-turn-only `used_stateful_tools` detection, and per-turn `turn_inspection` emission.
3. Add unit + multi-turn integration tests verifying:
   - Turn 1 FAQ $\to$ cached; Turn 1 paraphrase $\to$ direct hit.
   - Turn 1 `REASONING` $\to$ Turn 2 skips `gemini-decision-1` (`routing_latency_ms == 0`).
   - Turn 1 `get_customer_account` $\to$ Turn 2 policy question uses `<cached_reference>` without false `used_stateful_tools=True` leakage.
   - Checkpointed `state["messages"]` keeps `HumanMessage`, `ToolMessage`, and `AIMessage` masked at rest across turns while `display_response` restores non-secret PII.
   - Turn 2 introducing a second email does not overwrite Turn 1's `[EMAIL_ADDRESS_1]` in `pii_vault`.

---

## Milestone 8.2: FastAPI Streaming Backend & Security-Transparent Frontend

Expose the conversational agent over an async **FastAPI Server-Sent Events (SSE)** backend and build a clean, portfolio-ready chat interface with a **per-message Security & LLM-Input Inspector**.

### The Problem:
1. **Sync Blocking UX**: Waiting 3–5 seconds for an entire LangGraph tool loop before showing a single word feels broken to users and reviewers.
2. **Streaming vs. Outbound Guardrails**: Streaming raw LLM tokens straight to the client risks flashing un-restored `[PERSON_1]` tokens or leaking a canary token before `output_firewall_node` runs.
3. **Invisible Security Layer**: Standard chat UIs hide the most impressive engineering in this project—recruiters cannot see that credit cards, API keys, and emails were stripped locally before hitting the LLM API.

### The Solution:

#### 1. FastAPI Async Streaming Server (`customer_support_account_operations_agent/api/` or `api/`)
- **Startup Lifespan Optimization**: Load heavy singletons (`PresidioPIIMasker` spaCy model, `PolicyRetriever` cross-encoder reranker, `SemanticCache`, `SqliteSaver`) once in FastAPI's `lifespan` context manager so every chat turn executes with warm in-memory models.
- **Core Endpoints**:
  - `POST /api/chat/stream`: Accepts `{thread_id, account_id, message}` and returns `StreamingResponse(..., media_type="text/event-stream")` emitting structured SSE events:
    - `stage:security`: `{pii_entities_masked, injection_score, security_blocked, blocked_reason, masked_normalized_text, sandboxed_llm_input}`
    - `stage:cache`: `{cache_mode, similarity, latency_ms, reference_preview}`
    - `stage:routing`: `{selected_tier, sticky_tier, model, provider, routing_latency_ms, router_skipped}`
    - `tool:start` / `tool:end`: Tool name, sanitized arguments, redacted result preview, latency
    - `token`: Incremental assistant text chunks (with lightweight canary prefix guard)
    - `message:final`: Output from `output_firewall_node` (PII-restored + credential-redacted final text, token usage, estimated cost, Langfuse trace ID) so the UI reconciles `[PERSON_1]` cleanly on completion
    - `done` / `error`: Stream termination signal
  - `GET /api/threads/{thread_id}`: Returns persisted messages + per-turn inspection metadata for reloading a conversation.
  - `GET /api/accounts`: Lists seeded demo accounts (`acc_free_101`, `acc_pro_202`, `acc_enterprise_303`) to test BOLA authorization in real time.
  - `GET /api/health`: Verifies Qdrant collection, SQLite DB, and configured provider readiness.

#### 2. Security-Transparent Chat Frontend (FastAPI-Served Zero-Build Web UI)
*(Note: Using a clean, modern static HTML/CSS/JS single-page app served directly by FastAPI avoids Node/npm build dependencies and launches with one `uvicorn` command, while remaining easy to replace with React/Vite later.)*

- **Core Chat Experience**:
  - Multi-turn streaming chat with markdown rendering, live tool-execution pills (`Searching HubSpot ToS...`, `Checking Account...`), and session/thread management.
  - **Active Account Switcher** (Free / Pro / Enterprise) bound server-side as `authorized_account_id` to demonstrate BOLA/IDOR enforcement live.
  - **Quick Demo Scenario Buttons** (Policy FAQ, Repeat Paraphrase Cache Hit, Account Lookup with PII, Prompt Injection Attempt, Unauthorized `$500` Refund Escalation) for instant 1-click demos.
- **Per-Message "LLM Input / Security Inspector" Dropdown (The Key Differentiator)**:
  - Unobtrusive collapsed button on every message exchange (e.g., `Security & LLM Payload ▾`), keeping regular chat clean.
  - Expanding it reveals a stage-by-stage verification drawer for that exact turn:
    1. **Sanitized Payload Sent to LLM**: Side-by-side or highlighted view of the exact PII-stripped + `<untrusted_user_input>`-sandboxed message sent to the external LLM API—visually proving raw credit cards, API keys, emails, and names never left the local server.
    2. **Security Firewall Verdict**: Local Presidio entity counts + `Prompt Guard 2` probability score + Canary status.
    3. **Cache & Routing Telemetry**: `DIRECT_HIT` vs `REFERENCE_HINT` vs `MISS`, `FAST` vs `REASONING` (`sticky_tier`), model used, and turn latency/cost breakdown.

### Hands-on Task:
1. Install backend dependencies (`fastapi`, `uvicorn`, `langgraph-checkpoint-sqlite`, `httpx`) and pin them in `requirements.txt`.
2. Build the FastAPI app (`api/server.py`, `api/schemas.py`) with `lifespan` singleton initialization and SSE streaming over `conversational_support_agent.py`.
3. Build the frontend (`frontend/index.html`, `frontend/app.js`, `frontend/styles.css`) served at `/` by FastAPI, featuring live SSE token/tool streaming, account switcher, and the per-message expandable **LLM Payload & Security Inspector**.
4. Write FastAPI `TestClient` / `httpx.AsyncClient` tests verifying `/api/health`, `/api/accounts`, SSE event ordering on `/api/chat/stream`, and multi-turn `thread_id` persistence.

---

## Milestone 8.3: Portfolio Polish, Project Organization & Complete Documentation

Smooth out the entire repository into a **resume-ready portfolio project** with clean structure, reproducible setup, and clear documentation across every folder.

### Architectural Decision: Organize Without Breaking Imports
Because `customer_support_account_operations_agent/` directly imports from root packages (`utils/`, `hybrid_rag/`, `chunking_comparison_lab/`) and `study/4th–7th-week.md` link to exact relative paths, **we leave the Weeks 1–6 module folders in their existing top-level locations** and organize the repository as a **Capstone-First Curriculum Monorepo**:
- [x] **Preserve top-level package layout** (no folder shuffling that would break imports, Qdrant paths, or existing study links).
- [x] **Update `.gitignore`** with runtime artifacts including `qdrant_semantic_cache/`, temporary `.db` journals, and `.pytest_cache/`.
- [x] **Update `requirements.txt`** with `pytest` and all Weeks 1–8 dependencies plus the spaCy model installation note.
- [x] **Create `.env.example`** documenting required API keys and optional Langfuse/JWT/provider configuration without committing secrets.
- [ ] **Root clutter audit & full `pytest` verification** (`TODO.md`, `loop_chain.py`, `loop_chain_agent.py` audit and single-command launch/test run).

### Documentation Deliverables:
1. [x] **Base [`README.md`](file:///mnt/Storage/Projects/AI/README.md) (Portfolio Showcase)**:
   - Leads with the **Enterprise Customer Support & Account Operations Agent** Capstone: system architecture Mermaid diagram, key engineering highlights (OWASP LLM Top 10 guardrails, Presidio local PII vault, sticky KV-cache routing, turn-aware Qdrant semantic caching, FastAPI SSE streaming + Security Inspector UI), verified benchmark metrics (`84.0%` raw $\to$ `100%` security / `34.0%` token reduction), and copy-paste Quickstart.
   - Includes a clean **Repository Map (Weeks 1–8 Progression)** linking every module folder to its concept and README.
2. [x] **Capstone `README.md`** ([`customer_support_account_operations_agent/README.md`](file:///mnt/Storage/Projects/AI/customer_support_account_operations_agent/README.md)):
   - Detailed guide to every subsystem (`database/`, `retrieval/`, `tools/`, `agents/`, `observability/`, `evaluation/`, `security/`, `optimization/`, `api/`, `frontend/`), how to seed data, ingest policies, run evaluations, and launch the web app—complete with UI screenshots.
3. [x] **12 Per-Folder `README.md` Files** across all engineering modules:
   - `basic_llm/README.md` — Multi-provider API fundamentals, streaming, structured output
   - `resume_score/README.md` — Structured extraction & scoring pipeline
   - `rag/README.md` — Baseline RAG foundations
   - `vector_db_rag/README.md` — Local Qdrant storage & vector search fundamentals
   - `chunking_comparison_lab/README.md` — Naive vs. recursive vs. structure-aware chunking & retrieval evals
   - `hybrid_rag/README.md` — **How Hybrid RAG works**: Dense Qdrant + Sparse BM25 + Reciprocal Rank Fusion ($k=60$) + Cross-Encoder Reranking, and how it powers `PolicyRetriever` in the capstone
   - `pre_retrieval/README.md` — Query rewriting, HyDE, and Anthropic-style contextual retrieval
   - `evaluation/README.md` — RAGAS evaluation pipeline and `ragas_scorecard.csv`
   - `agents/README.md` — Progression from native tool calling $\to$ ReAct $\to$ LangGraph $\to$ Agentic RAG $\to$ Multi-Agent Supervisor/Swarm
   - `mcp_servers/README.md` — Raw JSON-RPC 2.0 MCP wire client, FastMCP servers, and LangGraph MCP adapters
   - `utils/README.md` — Unified multi-provider LLM abstraction (`get_chat_model`, `get_decision_model`, `PROVIDER_MODELS`)
   - `study/README.md` — Index of Week 4–8 roadmaps, interview drills, and `LEARNING_METHODOLOGY.md`

### Resume Line Unlocked (Week 7 + Week 8 Combined):
> *"Engineered and shipped a full-stack, multi-turn Enterprise Customer Support Agent (LangGraph + FastAPI SSE + Qdrant Hybrid RAG), featuring local Presidio PII tokenization with a live per-message LLM payload inspector, OWASP prompt-injection & deterministic BOLA/refund guardrails, KV-cache-preserving sticky model routing, and an automated LLM-as-a-Judge CI regression suite."*

---

# Week 8 Study Notes & Interview Drill Questions

## Milestone 8.1: Conversational Multi-Turn Support Agent

### What We Built:
1. **Thread-Persistent State Schema ([`agents/state.py`](file:///mnt/Storage/Projects/AI/customer_support_account_operations_agent/agents/state.py))**: Added `ConversationalSupportState` extending the Milestone 7.4/7.5 schema with `turn_count`, `sticky_tier`, `cache_mode`, `cached_reference`, `routing_skipped_reason`, `display_response`, and a per-turn `turn_inspection` telemetry snapshot while keeping `SupportAgantState`, `HardenedSupportState`, and `OptimizedSupportState` untouched.
2. **Pure Multi-Turn Helper Layer ([`agents/conversational_helpers.py`](file:///mnt/Storage/Projects/AI/customer_support_account_operations_agent/agents/conversational_helpers.py))**:
   - `clone_masker_with_vault`: Shares the heavy spaCy/Presidio NLP engine while isolating per-thread vaults and reconstructing entity `counters` from the max existing `[ENTITY_N]` index so Turn 2+ never collides with Turn 1 placeholders.
   - `get_current_turn_messages` & `did_current_turn_use_stateful_tools`: Slices messages from the latest `HumanMessage` onward so `STATEFUL_TOOL_NAMES` checks never bleed across turns.
   - `format_conversation_context`: Compacts prior `HumanMessage`/`AIMessage` turns (stripping `<untrusted_user_input>` fences and intermediate `ToolMessage` chatter) for context-aware routing on Turn 2+.
   - `build_cached_reference_block`: Formats `<cached_reference>` prompt blocks for non-mutating Turn 2+ RAG-bypass hints.
3. **Checkpointed Conversational LangGraph Agent ([`agents/conversational_support_agent.py`](file:///mnt/Storage/Projects/AI/customer_support_account_operations_agent/agents/conversational_support_agent.py))**:
   - Compiles with a thread-keyed checkpointer (`MemorySaver` default, pluggable `SqliteSaver` for API persistence) and pins `hardened_system_prompt` (including the session `CanaryTokenGuard` token) once at build time so `SystemMessage[0]` stays byte-identical across turns.
   - **`input_firewall_node`**: Masks PII with vault continuity and runs `PromptInjectionClassifier` **only** on the latest normalized `HumanMessage`.
   - **`cache_lookup_node`**: Executes `DIRECT_HIT` short-circuit (`selected_tier="CACHE"`) on Turn 1 FAQ hits, vs. `REFERENCE_HINT` injection (`<cached_reference>` on a `model_copy` of the latest `HumanMessage` in `agent_node`, leaving checkpointed `state["messages"]` clean) on Turn 2+ hits.
   - **`model_router_node`**: Passes `conversation_context` on Turn 2+ while `sticky_tier == "FAST"`, and latches monotonically once `sticky_tier == "REASONING"` (`routing_latency_ms = 0.0`, `decision_input_tokens = 0`).
   - **`tool_firewall_node` & Dual-Channel `output_firewall_node`**: Masks PII in trailing `STATEFUL_TOOL_NAMES` `ToolMessage`s once by `id` (skipping `search_billing_policy`), keeps checkpointed `AIMessage`s masked at rest (rewriting only on canary leaks), writes PII-restored + credential-redacted text to `display_response`, and gates `SemanticCache.store(...)` strictly to unblocked, stateless Turn 1 misses.
4. **Offline Multi-Turn Verification Suite (`13` tests passing)**:
   - [`agents/tests/test_conversational_helpers.py`](file:///mnt/Storage/Projects/AI/customer_support_account_operations_agent/agents/tests/test_conversational_helpers.py): **6 passed** (state schema fields, Turn 2 vault counter continuity & sparse max-index recovery, current-turn-only stateful tool slicing, context formatting/truncation, and `<cached_reference>` block construction).
   - [`agents/tests/test_conversational_agent.py`](file:///mnt/Storage/Projects/AI/customer_support_account_operations_agent/agents/tests/test_conversational_agent.py): **7 passed** (Turn 1 FAQ miss $\to$ cross-thread paraphrase `DIRECT_HIT`, sticky `REASONING` router bypass, `FAST` $\to$ `REASONING` escalation + sticky latch, masked-at-rest `ToolMessage`/`AIMessage` + Turn 2 `REFERENCE_HINT` without cache write-back or `used_stateful_tools` bleed, Turn 2 second-email vault isolation, Turn 2 injection blocking preserving history/sticky tier with single-turn classifier scope, and canary leak redaction in both `state["messages"]` and `display_response`).

### Real Insights & Multi-Turn Engineering Takeaways:
* **Masked-at-Rest Invariant Enables Prefix KV-Cache Reuse**: Re-masking historical turns on every request wastes NLP cycles and risks boundary/placeholder drift that invalidates the entire provider KV-cache prefix. Masking each `HumanMessage` and stateful `ToolMessage` **once** by LangGraph message `id`—and pinning `SystemMessage[0]` + the canary token once per session—keeps the `System + Human + AI + Tool` prefix byte-identical across turns.
* **Why `output_firewall_node` Overwriting `AIMessage` Leaks PII on Turn 2+**: In Milestone 7.5 (single-turn), overwriting `state["messages"][-1]` with PII-restored text was harmless because execution stopped at `END`. In multi-turn conversations, restored names/emails inside checkpointed `AIMessage`s would be fed straight back to the cloud LLM on Turn 2+. Separating **LLM-facing masked history** (`state["messages"]`) from **user-facing restored output** (`display_response`) closes this leak completely without touching the KV prefix.
* **Vault Counter Collision Bug in Cloned Maskers**: Cloning a shared `PresidioPIIMasker` with an empty `counters = {}` dictionary causes Turn 2's first new email (`bob@company.org`) to mint `[EMAIL_ADDRESS_1]` and silently overwrite Turn 1's `[EMAIL_ADDRESS_1]` (`alice@company.org`). Reconstructing `counters` from existing vault indices in `clone_masker_with_vault` preserves monotonic placeholder numbering across turns.
* **Scoping `STATEFUL_TOOL_NAMES` to the Current Turn**: Scanning all of `state["messages"]` permanently marks Turn 2+ as `used_stateful_tools = True` after any Turn 1 `get_customer_account` call—breaking Turn 2 policy telemetry and cache diagnostics. Slicing from the most recent `HumanMessage` (`get_current_turn_messages`) isolates each turn's tool provenance.
* **Turn 2+ Cache-as-Reference vs. the `$0.00` Bottleneck**: On Turn 2+, short-circuiting to `END` ignores conversation history, and writing Turn 2 answers back poisons the global cache with thread-specific assumptions. Injecting `<cached_reference>` into the active LLM call cannot achieve `$0.00` LLM cost or `<15 ms` TTFT (the LLM still synthesizes over prior turns), **but** it eliminates the expensive Hybrid BM25 + Cross-Encoder Reranker tool round-trip on standalone mid-thread policy questions.

---

### Interview Drill Questions: Milestone 8.1

#### Q1: "Why can per-turn model routing hurt latency and cost in a multi-turn agent, and how does sticky routing fix it?"
* **KV-Cache Thrashing**: Frontier and reasoning providers cache attention Key/Value tensors across shared conversation prefixes (`System + prior turns`). If Turn 1 runs on `REASONING`, Turn 2 downgrades to `FAST`, and Turn 3 switches back to `REASONING`, the `REASONING` provider's prefix continuity is broken and `FAST` had to cold-prefill the entire Turn 1 history from scratch.
* **Monotonic Sticky Escalation**: Allow `FAST` $\to$ `REASONING` escalation when complexity rises (passing compact `conversation_context` to `gemini-decision-1` on Turn 2+), then latch `sticky_tier = "REASONING"` in thread state. Subsequent turns skip `model_router` (`0.0 ms`, `0` decision tokens) and reuse the warm `REASONING` prefix KV cache.

#### Q2: "How should Semantic Caching behave differently on Turn 1 vs. Turn 2+ in a conversational agent?"
* **Turn 1 (`DIRECT_HIT` + Gated Write-Back)**: A standalone Turn 1 FAQ has zero prior thread state, so a high-similarity (`>= 0.80`) hit in Qdrant can short-circuit straight to `output_firewall` $\to$ `END` in `<15 ms` at `$0.00` LLM cost. Write-back is gated strictly to `turn_count == 1`, non-volatile queries, unblocked inputs, and `used_stateful_tools == False`.
* **Turn 2+ (`REFERENCE_HINT`, Never Write Back)**: Returning a static Turn 1 FAQ verbatim breaks follow-ups like *"Does that apply to Pro too?"*, and caching a Turn 2 answer under Turn 2's phrasing poisons future users. Instead, inject the matched answer inside a `<cached_reference>` block on a transient `model_copy` of the latest `HumanMessage` so the active LLM adapts it to the thread (skipping Hybrid RAG + Reranker) without polluting checkpointed `state["messages"]` or Qdrant.

#### Q3: "How do you keep PII out of cloud LLMs across 5+ turns without breaking KV-cache prefixes or diluting Prompt Guard 2?"
* **Masked-at-Rest State + Dual-Channel Output**: Mask inbound `HumanMessage`s once in `input_firewall_node` and stateful account `ToolMessage`s once in `tool_firewall_node`, storing only `[ENTITY_N]` tokens inside checkpointed `state["messages"]`. Keep `AIMessage`s masked in state too, emitting PII-restored + credential-redacted text exclusively through `display_response`. Because historical messages are never re-masked or rewritten, the KV prefix stays byte-identical.
* **Single-Turn Classifier Scope**: Run `PromptInjectionClassifier` (`meta-llama/llama-prompt-guard-2-86m`) **only** on the latest normalized `HumanMessage`. Passing multi-turn history or long policy `ToolMessage` chunks dilutes the injection signal, risks truncating the newest attack payload, and invalidates the calibrated `0.05` single-turn threshold; multi-turn escalation is bounded instead by `<untrusted_user_input>` sandboxing, pinned session canaries, and deterministic `ActionGuard` tool rules.

---

## Milestone 8.2: FastAPI SSE Streaming, JWT BOLA Isolation & Security-Transparent React UI

### What We Built:
1. **JWT Auth & Server-Derived Identity ([`api/auth.py`](file:///mnt/Storage/Projects/AI/customer_support_account_operations_agent/api/auth.py))**:
   - `find_account_by_identifier` resolves demo accounts by `account_id` or case-insensitive email; `create_access_token` / `decode_access_token` issue and validate HS256 JWTs (`sub = account_id`).
   - `get_current_account_id` extracts the `Bearer <token>` header so `POST /api/chat/stream`, `GET /api/threads`, and `GET /api/threads/{thread_id}` derive the caller's identity cryptographically rather than trusting client-supplied IDs.
2. **UI History Store & Credential-Safe Persistence ([`api/chat_store.py`](file:///mnt/Storage/Projects/AI/customer_support_account_operations_agent/api/chat_store.py))**:
   - `ChatHistoryStore` persists per-account threads and structured turn records (`user_display`, `assistant_display`, `thinking`, `tool_calls`, `turn_inspection`, `telemetry`) in SQLite (`chat_history.db`), enforcing `403` ownership checks on `ensure_thread` and `get_thread`.
   - `redact_credentials_for_storage` runs Presidio + regex redaction over stored user/assistant text so raw credit cards and `sk_live_...` / `sk_test_...` keys never hit disk in plaintext.
3. **API Contracts ([`api/schemas.py`](file:///mnt/Storage/Projects/AI/customer_support_account_operations_agent/api/schemas.py))**:
   - Typed Pydantic schemas (`LoginRequest`, `LoginResponse`, `AccountSummary`, `ChatStreamRequest`, `ThreadSummary`, `ConversationTurnRecord`, `ThreadDetailResponse`, `HealthResponse`) with API keys masked via `DeterministicActionGuard.mask_secret`.
4. **Token-Level Streaming Sanitizer & Reasoning Extractor ([`api/streaming.py`](file:///mnt/Storage/Projects/AI/customer_support_account_operations_agent/api/streaming.py))**:
   - `extract_reasoning_and_text_from_chunk` normalizes reasoning vs. answer deltas across Groq (`additional_kwargs["reasoning_content"]`) and Gemini/Anthropic (`content` blocks with `type == "thinking"` vs `"text"`).
   - `TokenStreamSanitizer` buffers trailing partial `[ENTITY_N]` placeholders (up to `_MAX_BRACKET_LOOKAHEAD = 32` chars) and `CANARY_SECRET_` / session canary prefixes mid-stream, restoring non-credential PII while redacting credit cards and API keys before emitting `token` SSE frames.
5. **FastAPI Lifespan Server & React + Vite SPA ([`api/server.py`](file:///mnt/Storage/Projects/AI/customer_support_account_operations_agent/api/server.py), [`frontend/`](file:///mnt/Storage/Projects/AI/customer_support_account_operations_agent/frontend/))**:
   - `create_app` initializes heavy singletons once in `lifespan` (`PresidioPIIMasker`, `InjectionShield(threshold=0.05)`, `DeterministicActionGuard`, `SemanticCache`, `TieredModelRouter`, `ChatHistoryStore`, `AsyncSqliteSaver`, and `get_retriever()`), then caches per-account compiled graphs (`_get_agent_for_account` with `enable_reasoning=True` on the `REASONING` tier) sharing those singletons.
   - `POST /api/chat/stream` drives `agent.astream_events(..., version="v2")`, streaming `session:init`, `stage:security`, `stage:cache`, `stage:routing`, `tool:start` / `tool:end`, `thinking`, `token`, `message:final`, and `done` SSE events.
   - Serves the built React 19 + Vite 6 SPA from `frontend/dist/` (`src/App.jsx`, `src/api.js`, `src/components/`, `src/styles.css`) with live streaming, thinking/tool pills, JWT account switching, and the expandable per-turn Security & LLM Payload Inspector.
6. **Verified Test Suite (`31` tests passing across `api/tests/` + `agents/tests/`)**:
   - `api/tests/` (**18 passed**): `test_api_server.py` (**5 passed**), `test_auth_and_store.py` (**6 passed**), `test_streaming_sanitizer.py` (**7 passed**).
   - `agents/tests/` (**13 passed**): `test_conversational_agent.py` (**7 passed**), `test_conversational_helpers.py` (**6 passed**).

### Real Insights & Full-Stack Engineering Takeaways:
* **`AsyncSqliteSaver` vs. Sync `SqliteSaver` for `astream_events`**: LangGraph's `agent.astream_events(..., version="v2")` executes checkpoints asynchronously inside FastAPI's event loop. Passing a sync `SqliteSaver` fails at runtime on async checkpoint reads/writes; entering `AsyncSqliteSaver.from_conn_string(...)` via `contextlib.AsyncExitStack` inside `lifespan` keeps async checkpointing non-blocking and cleanly closed on shutdown.
* **Dual SQLite Persistence (LangGraph Checkpoints vs. `ChatHistoryStore`)**: LangGraph's `checkpoints.db` must keep `HumanMessage`, `ToolMessage`, and `AIMessage` **masked at rest** (`[PERSON_1]`, `[EMAIL_ADDRESS_1]`) so Turn 2+ LLM calls never see raw PII and prefix KV caches stay stable. Meanwhile, `ChatHistoryStore` (`chat_history.db`) stores the UI-ready `user_display`, `assistant_display` (with credentials redacted), `thinking`, `tool_calls`, and `turn_inspection` snapshots so reloading a thread renders clean human-readable history without re-running the graph or leaking secrets.
* **Lookahead Buffering in `TokenStreamSanitizer`**: Naive token-by-token streaming flashes raw `[PER` + `SON_1]` fragments or partial `CANARY_SECRET_...` leaks before the closing `]` or full token arrives. Holding back any trailing `[` without a closing `]` (up to 32 chars) and any suffix matching a prefix of `CANARY_SECRET_` / `canary_token` prevents placeholder flicker and mid-stream canary leaks, while `message:final` reconciles the authoritative `output_firewall_node` text.
* **Per-Account Graph Caching with Shared `lifespan` Singletons (Zero-RAM-Overhead BOLA)**: Binding `authorized_account_id` at graph compile time (`_get_agent_for_account`) isolates `ActionGuard` tool permissions per authenticated JWT subject. Because every per-account graph reuses the same `app.state` singletons (`PresidioPIIMasker` spaCy model, `InjectionShield` Prompt Guard 2 weights, `SemanticCache`, `TieredModelRouter`, `AsyncSqliteSaver`), caching one compiled graph per active account adds negligible RAM overhead.

---

### Interview Drill Questions: Milestone 8.2

#### Q1: "Why choose Server-Sent Events (SSE) over WebSockets for streaming an LLM agent?"
* **Unidirectional Token & Stage Telemetry**: In a request/response chat turn, the client sends one JSON prompt (`POST /api/chat/stream`) and receives an ordered stream of typed events (`session:init`, `stage:security`, `stage:cache`, `stage:routing`, `tool:start`/`tool:end`, `thinking`, `token`, `message:final`, `done`). SSE fits this half-duplex pattern natively over standard HTTP without WebSocket handshake/heartbeat/reconnect state machines.
* **Operational Simplicity**: SSE works cleanly with standard HTTP `Authorization: Bearer <jwt>` headers, reverse proxies, and FastAPI `StreamingResponse`, while allowing easy client cancellation via `AbortController`. WebSockets only become necessary for full-duplex bidirectional audio/video or mid-generation client interrupts over a persistent socket.

#### Q2: "How do you stream LLM tokens in real time without bypassing outbound DLP or Canary leak firewalls?"
* **Streaming Lookahead (`TokenStreamSanitizer`)**: Buffer trailing characters whenever a chunk ends inside an unclosed `[ENTITY_N]` placeholder (`[` without `]`, bounded by 32 chars) or matches a prefix of `CANARY_SECRET_` / the session canary. Non-credential PII (`[PERSON_1]`) is restored on the fly, credit cards and API keys are redacted, and if a canary appears, `canary_triggered = True` immediately suppresses all remaining tokens and clears the buffer.
* **Post-Graph Authoritative Reconciliation**: Once the stream reaches `output_firewall_node`, emit `message:final` with the firewall's authoritative `display_response` so the UI replaces or reconciles the streamed buffer cleanly.

#### Q3: "How do you enforce BOLA/IDOR isolation in an AI agent backend without trusting the LLM?"
* **Cryptographic Identity Outside the Prompt**: Authenticate the user via HS256 JWT (`get_current_account_id` in `api/auth.py`) and derive `account_id` strictly from the verified token's `sub` claim—never from a body parameter or LLM-generated tool argument.
* **Deterministic Tool & Store Enforcement**: Bind that server-verified `account_id` into both `ChatHistoryStore` (`403` on cross-account `thread_id` access) and the per-account compiled LangGraph (`_get_agent_for_account` $\to$ `DeterministicActionGuard`). Even if a prompt injection tricks the LLM into requesting another user's `acc_...` or `thread_id`, deterministic Python code rejects it before any DB read or state mutation occurs.

---

## Milestone 8.3: Designing a Verifiable, Evaluation-Backed AI Engineering Portfolio Repository

### What We Built:
1. **Repository & Environment Hygiene**:
   - Updated [`.gitignore`](file:///mnt/Storage/Projects/AI/.gitignore) to exclude `qdrant_semantic_cache/` and local runtime/test artifacts.
   - Updated [`requirements.txt`](file:///mnt/Storage/Projects/AI/requirements.txt) with `pytest` and explicit spaCy model installation instructions.
   - Created [`.env.example`](file:///mnt/Storage/Projects/AI/.env.example) as a safe, reproducible template for LLM provider, Langfuse, and JWT configuration.
2. **Capstone-First Portfolio Documentation**:
   - Wrote the root [`README.md`](file:///mnt/Storage/Projects/AI/README.md) as a portfolio showcase leading with the capstone architecture, verified security/optimization benchmarks, and a Weeks 1–8 repository map without breaking cross-package imports.
   - Wrote [`customer_support_account_operations_agent/README.md`](file:///mnt/Storage/Projects/AI/customer_support_account_operations_agent/README.md) with subsystem guides, setup/eval commands, and UI screenshots demonstrating the live Security & LLM Payload Inspector.
   - Wrote **12 module `README.md` files** (`basic_llm`, `resume_score`, `rag`, `vector_db_rag`, `chunking_comparison_lab`, `hybrid_rag`, `pre_retrieval`, `evaluation`, `agents`, `mcp_servers`, `utils`, `study`) so every stage of the learning progression is self-contained and navigable.

### Real Insights & Portfolio Engineering Takeaways:
* **Capstone-First Monorepo Over Destructive Reorganization**: Restructuring top-level directories right before shipping breaks cross-module imports (`utils/`, `hybrid_rag/`, `chunking_comparison_lab/`), Qdrant collection paths, and historical study links. Keeping stable top-level paths while elevating the capstone in the root `README.md` gives recruiters an immediate entry point without introducing regression risk.
* **Verifiability Beats Adjective-Heavy READMEs**: Claims like *"enterprise-grade"* or *"hallucination-free"* carry little weight in technical interviews unless backed by reproducible artifacts—pytest suites (`31` offline/API tests in Week 8), RAGAS/LLM-as-a-Judge scorecards, before/after token & security benchmarks (`84.0%` $\to$ `100%` security, `34.0%` token reduction), and UI screenshots showing the exact sanitized LLM payload.
* **Reproducibility Is Part of System Design**: Missing `.env.example` templates, unpinned test runners (`pytest`), undocumented NLP model downloads (spaCy), or committed local vector-cache directories (`qdrant_semantic_cache/`) signal prototype code rather than production engineering.

---

### Interview Drill Questions: Milestone 8.3

#### Q1: "How do you structure an AI engineering portfolio repository so a reviewer can verify your claims in under five minutes?"
* **Lead With the End-to-End Capstone**: Put the system architecture diagram, a concise summary of measured trade-offs (latency, cost, security pass rates), and copy-paste setup/run commands at the top of the root `README.md`, while linking supporting labs (`hybrid_rag/`, `evaluation/`, `chunking_comparison_lab/`) as an organized progression map.
* **Pair Every Claim With an Executable Artifact**: Link security/routing claims directly to deterministic `pytest` suites, RAG quality claims to evaluation scripts/scorecards, and UX/observability claims to screenshots or live inspectors—plus clean `.env.example` and `requirements.txt` files so anyone can reproduce the environment.

#### Q2: "What distinguishes a production-minded AI repo from a collection of LLM notebooks?"
* **Separation of Concerns & Deterministic Boundaries**: Reusable shared abstractions (`utils/`), typed API schemas (`api/schemas.py`), deterministic guardrails outside the LLM prompt (`ActionGuard`, JWT auth, Presidio PII vault), and clean `.gitignore` hygiene that keeps local caches (`qdrant_semantic_cache/`), SQLite journals, and secrets out of version control.
* **Evaluation-Driven Iteration**: Every architectural upgrade—from chunking and Hybrid RRF to Prompt Guard 2 thresholds and semantic caching—is justified by measurable offline tests and regression gates rather than ad-hoc manual prompting.
