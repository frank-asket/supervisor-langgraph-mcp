# Supervisor LangGraph + MCP

Multi-agent **supervisor (router) + specialists** on **LangGraph**, with **config-driven** custom tools and optional **MCP over HTTP** (`tools/list`, `tools/call`).

## Setup

Python **3.11–3.13** recommended (LangChain may warn on 3.14+).

```bash
cd supervisor-langgraph-mcp
python -m venv .venv
source .venv/bin/activate
pip install -e .
export OPENAI_API_KEY=sk-...
```

Optional:

- `ROUTER_MODEL` / `AGENT_MODEL` (default: `gpt-4o-mini` or `OPENAI_MODEL`)

## Run

```bash
python -m supervisor_app.main
# or
supervisor-chat
```

## Configure

- `config/tools_config.json` — agents, custom tools, MCP servers (`enabled`, `url`, `headers`, `${ENV}` substitution).
- `workflow/workflow_router.md` and `workflow/workflow_{agent}.md` — prompts.

Enable an MCP server by setting `"enabled": true` and a reachable `url`. Custom demo tools work with MCP disabled.

## Layout

- `supervisor_app/graph.py` — router node, conditional routing, `ToolNode` loops per agent.
- `supervisor_app/mcp_client.py` — synchronous JSON-RPC HTTP client.
- `supervisor_app/mcp_tools.py` — MCP tool discovery + `StructuredTool` wrappers.
- `supervisor_app/custom_tools.py` — stub tools for local testing.
