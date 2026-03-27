"""Supervisor graph smoke tests with mocked LLMs (no API key)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from langchain_core.messages import AIMessage, HumanMessage

from supervisor_app.config_loader import load_tools_config
from supervisor_app.graph import SupervisorGraph, tools_from_config


def _project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def test_supervisor_graph_routes_to_metrics_and_finishes() -> None:
    root = _project_root()
    config = load_tools_config(root / "config" / "tools_config.json")
    tools = tools_from_config(config)

    router_llm = MagicMock()
    router_llm.invoke.return_value = MagicMock(content="metrics")

    bound_agent = MagicMock()
    bound_agent.invoke.return_value = AIMessage(content="metrics specialist done")

    agent_llm = MagicMock()
    agent_llm.bind_tools.return_value = bound_agent

    supervisor = SupervisorGraph(
        project_root=root,
        config=config,
        tools=tools,
        router_llm=router_llm,
        agent_llm=agent_llm,
    )

    result = supervisor.graph.invoke(
        {"messages": [HumanMessage(content="cpu usage last hour")]},
        config={"configurable": {"thread_id": "test-thread"}},
    )

    messages = result.get("messages") or []
    assert len(messages) >= 2
    last = messages[-1]
    assert isinstance(last, AIMessage)
    assert last.content == "metrics specialist done"
    assert result.get("next_agent") == "metrics"
