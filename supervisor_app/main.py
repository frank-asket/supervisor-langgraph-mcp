"""CLI entrypoint: load config, tools, compile graph, chat loop."""

from __future__ import annotations

import argparse
import os
import uuid
from pathlib import Path

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI

from supervisor_app.config_loader import load_tools_config
from supervisor_app.graph import SupervisorGraph, tools_from_config
from supervisor_app.mcp_tools import load_mcp_tools_for_config


def _project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def main() -> None:
    parser = argparse.ArgumentParser(description="Supervisor multi-agent chat (LangGraph + MCP)")
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Path to tools_config.json (default: <project>/config/tools_config.json)",
    )
    args = parser.parse_args()
    root = _project_root()
    cfg_path = args.config or (root / "config" / "tools_config.json")
    config = load_tools_config(cfg_path)

    tools = tools_from_config(config)
    mcp_tools, mcp_agent_map = load_mcp_tools_for_config(config.get("mcp_servers") or {})
    tools.extend(mcp_tools)

    router_model = os.environ.get("ROUTER_MODEL", os.environ.get("OPENAI_MODEL", "gpt-4o-mini"))
    agent_model = os.environ.get("AGENT_MODEL", os.environ.get("OPENAI_MODEL", "gpt-4o-mini"))

    router_llm = ChatOpenAI(model=router_model, temperature=0)
    agent_llm = ChatOpenAI(model=agent_model, temperature=0)

    supervisor = SupervisorGraph(
        project_root=root,
        config=config,
        tools=tools,
        router_llm=router_llm,
        agent_llm=agent_llm,
        tool_agent_overrides=mcp_agent_map,
    )
    graph = supervisor.graph
    thread_id = str(uuid.uuid4())

    print("Supervisor chat ready. Ctrl-D / empty line to exit.\n")
    while True:
        try:
            line = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            break
        result = graph.invoke(
            {"messages": [HumanMessage(content=line)]},
            config={"configurable": {"thread_id": thread_id}},
        )
        msgs = result.get("messages") or []
        last = msgs[-1]
        content = getattr(last, "content", str(last))
        print(f"assistant> {content}\n")


if __name__ == "__main__":
    main()
