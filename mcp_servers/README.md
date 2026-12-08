# MCP Servers (`mcp_servers/`)

Model Context Protocol (MCP) implementations progressing from **raw JSON-RPC 2.0 over stdio** to **FastMCP production servers**, **LangGraph MCP clients**, and a **multi-agent DevOps & Security Triage Swarm capstone** (Week 6, Milestones 6.3–6.6).

## Learning Progression Fit

- **Week 6 (Milestones 6.3–6.4)**: Demystifies MCP at the wire level (`raw_math_server.py`, `native_mcp_wire_client.py`) before adopting the official `FastMCP` Python SDK (`production_server.py`, `devops_server.py`).
- **Week 6 (Milestones 6.5–6.6)**: Connects autonomous LangGraph agents and a multi-agent swarm (`langgraph_mcp_agent.py`, `devops_swarm_capstone.py`) to external MCP servers over stdio.

## Key Files & Symbols

- [`raw_math_server.py`](./raw_math_server.py): Dependency-free JSON-RPC 2.0 stdio MCP server (`send_response`, `log_debug`, `main`).
- [`native_mcp_wire_client.py`](./native_mcp_wire_client.py): Raw stdio MCP client (`NativeMCPClient`) that spawns `production_server.py` and performs the JSON-RPC 2.0 handshake.
- [`production_server.py`](./production_server.py): `FastMCP` server (`"production-rag-tools"`) exposing tools (`calculate`, `query_knowledge_base`), a resource (`get_system_stats`), and a prompt (`city_comparison_prompt`).
- [`langgraph_mcp_agent.py`](./langgraph_mcp_agent.py): `run_mcp_agent()` — LangGraph agent dynamically loading tools from `production_server.py` over stdio.
- [`devops_server.py`](./devops_server.py): `FastMCP` DevOps & Cloud Security server exposing `get_fleet_telemetry`, `incident_runbook`, `calculate_waste`, and `check_port_exposure`.
- [`devops_swarm_capstone.py`](./devops_swarm_capstone.py): Milestone 6.6 capstone (`CriticOutput`, `DevOpsState`, `build_devops_swarm`, `run_devops_capstone`) connecting a LangGraph swarm to `devops_server.py` with `ExecutionMetrics`.

## Prerequisites

- **Environment variables**:
  - `AI_PROVIDER` (`google`, `groq`, or `opencode`) and the corresponding API key (`GOOGLE_API_KEY`, `GROQ_API_KEY`, or `OPENCODE_API_KEY`) for `langgraph_mcp_agent.py` and `devops_swarm_capstone.py` (via `utils.llm_provider`).
- **Packages**: Official `mcp` Python SDK (`FastMCP`), `langchain-mcp-adapters`, and `langgraph`.

## How to Run

Run client/agent scripts from the repository root (they automatically spawn their target MCP server subprocess over stdio):

```bash
python mcp_servers/native_mcp_wire_client.py
python mcp_servers/langgraph_mcp_agent.py
python mcp_servers/devops_swarm_capstone.py
```

You can also run a standalone server directly over stdio if connecting from an external MCP host:

```bash
python mcp_servers/raw_math_server.py
python mcp_servers/production_server.py
python mcp_servers/devops_server.py
```

---

[← Back to Root README](../README.md)
