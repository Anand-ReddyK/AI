# Agents (`agents/`)

Progressive agent engineering labs spanning **native tool calling**, **ReAct loops**, **LangGraph state machines**, **Adaptive/Corrective Agentic RAG**, and **multi-agent coordination** (Weeks 5–6).

## Learning Progression Fit

Follows the repository's native-first progression:
- **Week 5 (Milestones 5.1–5.3)**: Build raw OpenAI/Groq tool-calling and ReAct loops from scratch (`native_tool_calling/`, `ReAct_pattern/`), observe their failure modes (infinite loops, context exhaustion, state loss), then transition to deterministic **LangGraph** state machines (`langgraph_agent/`) and **Agentic CRAG** (`agentic_rag/`).
- **Week 6 (Milestones 6.1–6.2)**: Scale beyond single-agent context/tool limits using **Centralized Supervisor** and **Decentralized Swarm Handoff** architectures (`multi_agent_system/`).

## Subdirectories & Key Symbols

- [`native_tool_calling/`](./native_tool_calling/) *(Week 5.1 — Native Wire Protocol)*
  - `sample_tools.py`: Pydantic argument schemas (`StockPriceArgs`, `CalculatorArgs`, `WeatherArgs`) and tool functions (`get_stock_price`, `calculate`, `get_weather`).
  - `tool_registry.py`: `RegisteredTool`, `ToolRegistry` for schema registration and safe dispatch.
  - `agent_runner.py`: `run_agent()` orchestrating parallel tool calls and error recovery over Groq.
- [`ReAct_pattern/`](./ReAct_pattern/) *(Week 5.2 — Raw ReAct & Failure Guards)*
  - `react_agent.py`: `CycleDetector`, `truncate_observation()`, `run_react_agent()`.
- [`langgraph_agent/`](./langgraph_agent/) *(Week 5.3 — LangGraph State Machines)*
  - `react_graph.py`: `AgentState`, `agent_node()`, `run_query()`, tools `get_stock_price`, `calculate`.
  - `react_interactive_graph.py`: Human-in-the-Loop (HITL) graph with `human_review_node()`, `custom_router()`, `run_interactive_session()`, tools `buy_shares`, `ask_human`.
- [`agentic_rag/`](./agentic_rag/) *(Week 5 — Adaptive & Corrective RAG)*
  - `state.py`: `AgenticRAGState`.
  - `rag_tools.py`: `RAGToolKit` (wraps `HybridRetriever` on `COLL_COVID_6PAGE_STRUCTURE` + DuckDuckGo web fallback).
  - `agentic_rag_grapg.py` *(note exact filename spelling)*: `RouteDecision`, `GradeDecision`, `router_node`, `local_retrieval_node`, `web_search_node`, `document_grader_node`, `transform_query_node`, `direct_chat_node`, `generate_node`, `route_destination`, `check_grading_result`, `run_agentic_rag`.
- [`multi_agent_system/`](./multi_agent_system/) *(Week 6.1–6.2 — Multi-Agent Patterns)*
  - `supervisor_pattern.py`: `SupervisorRouter`, `MultiAgentState`, `supervisor_node`, `researcher_node`, `analyst_node`, `route_next`, `run_supervisor_workflow`, `print_worker_trajectory` (with `ExecutionMetrics`).
  - `handoff_swarm.py`: `SwarmState`, `transfer_to_analyst`, `transfer_to_researcher`, `reduce_handoffs`, `run_agent_with_metrics`, `researcher_node`, `analyst_node`, `run_swarm_workflow`.

## Prerequisites

- **Environment variables**:
  - `GROQ_API_KEY` for `native_tool_calling/`, `ReAct_pattern/`, `langgraph_agent/`, and `agentic_rag/`.
  - `AI_PROVIDER` (`google`, `groq`, or `opencode`) + matching API key (`GOOGLE_API_KEY`, `GROQ_API_KEY`, or `OPENCODE_API_KEY`) for `multi_agent_system/` via `utils.llm_provider`.
- **Local Qdrant collection**: `COLL_COVID_6PAGE_STRUCTURE` (required by `agentic_rag/`).

## How to Run

Run from the repository root:

```bash
python agents/native_tool_calling/agent_runner.py
python agents/ReAct_pattern/react_agent.py
python agents/langgraph_agent/react_graph.py
python agents/langgraph_agent/react_interactive_graph.py
python agents/agentic_rag/agentic_rag_grapg.py
python agents/multi_agent_system/supervisor_pattern.py
python agents/multi_agent_system/handoff_swarm.py
```

---

[← Back to Root README](../README.md)
