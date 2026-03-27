"""LangGraph supervisor: router + specialist agents + ToolNode loops."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.tools import BaseTool
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from supervisor_app.custom_tools import CUSTOM_TOOL_FNS
from supervisor_app.state import State


class SupervisorGraph:
    def __init__(
        self,
        *,
        project_root: Path,
        config: dict[str, Any],
        tools: list[BaseTool],
        router_llm: BaseChatModel,
        agent_llm: BaseChatModel,
        tool_agent_overrides: dict[str, str] | None = None,
    ) -> None:
        self.project_root = project_root
        self.config = config
        self.agent_names: list[str] = list(config.get("agents") or [])
        self.default_agent: str = str(config.get("default_agent") or self.agent_names[0])
        self.router_llm = router_llm
        self.agent_llm = agent_llm
        self.tool_agent_overrides = tool_agent_overrides or {}

        self.agent_tools = self._partition_tools(tools)
        self.agent_llms = {
            name: self.agent_llm.bind_tools(self.agent_tools.get(name) or [])
            for name in self.agent_names
        }

        self._graph = self._build_graph()

    def _workflow_path(self, name: str) -> Path:
        return self.project_root / "workflow" / name

    def _load_text(self, path: Path) -> str:
        return path.read_text(encoding="utf-8")

    def _partition_tools(self, tools: list[BaseTool]) -> dict[str, list[BaseTool]]:
        tool_names_to_agent: dict[str, str] = {}
        for spec in self.config.get("tools") or []:
            if spec.get("enabled", True) and spec.get("name") and spec.get("agent"):
                tool_names_to_agent[str(spec["name"])] = str(spec["agent"])
        tool_names_to_agent.update(self.tool_agent_overrides)
        agent_tools: dict[str, list[BaseTool]] = {n: [] for n in self.agent_names}
        for tool in tools:
            agent = tool_names_to_agent.get(tool.name)
            agent = agent or self.default_agent
            if agent not in agent_tools:
                agent_tools[agent] = []
            agent_tools[agent].append(tool)
        return agent_tools

    @staticmethod
    def _get_last_human_content(messages: list[BaseMessage]) -> str:
        for m in reversed(messages):
            if isinstance(m, HumanMessage):
                content = m.content
                if isinstance(content, str):
                    return content
                if isinstance(content, list):
                    parts: list[str] = []
                    for block in content:
                        if isinstance(block, dict) and block.get("type") == "text":
                            parts.append(str(block.get("text", "")))
                    return "\n".join(parts).strip()
                return str(content)
        return ""

    def _router_node(self, state: State) -> dict[str, Any]:
        messages = state.get("messages") or []
        user_content = self._get_last_human_content(messages)
        router_prompt = self._load_text(self._workflow_path("workflow_router.md"))
        response = self.router_llm.invoke(
            [
                {"role": "system", "content": router_prompt},
                {"role": "user", "content": user_content or "(empty)"},
            ]
        )
        content = (response.content or "").strip().lower()
        pattern = r"\b(" + "|".join(re.escape(n) for n in self.agent_names) + r")\b"
        match = re.search(pattern, content)
        next_agent = match.group(1) if match else self.default_agent
        if next_agent not in self.agent_names:
            next_agent = self.default_agent
        return {"next_agent": next_agent}

    def _route_to_agent(self, state: State) -> str:
        return str(state.get("next_agent") or self.default_agent)

    def _run_agent(self, state: State, agent_name: str) -> dict[str, Any]:
        messages: list[BaseMessage] = list(state.get("messages") or [])
        prompt_name = f"workflow_{agent_name}.md"
        system_prompt = self._load_text(self._workflow_path(prompt_name))
        llm = self.agent_llms.get(agent_name) or self.agent_llm
        out = llm.invoke([{"role": "system", "content": system_prompt}, *messages])
        if not isinstance(out, AIMessage):
            out = AIMessage(content=getattr(out, "content", str(out)))
        return {"messages": [out]}

    def _make_agent_node(self, agent_name: str) -> Callable[[State], dict[str, Any]]:
        def _node(state: State) -> dict[str, Any]:
            return self._run_agent(state, agent_name)

        return _node

    def _build_graph(self) -> Any:
        graph_builder = StateGraph(State)
        graph_builder.add_node("router", self._router_node)
        graph_builder.add_edge(START, "router")

        router_edges = {name: f"{name}_agent" for name in self.agent_names}
        graph_builder.add_conditional_edges("router", self._route_to_agent, router_edges)

        for agent_name in self.agent_names:
            tools = self.agent_tools.get(agent_name) or []
            graph_builder.add_node(f"{agent_name}_agent", self._make_agent_node(agent_name))
            graph_builder.add_node(f"{agent_name}_tools", ToolNode(tools))
            graph_builder.add_conditional_edges(
                f"{agent_name}_agent",
                tools_condition,
                {"tools": f"{agent_name}_tools", "__end__": END},
            )
            graph_builder.add_edge(f"{agent_name}_tools", f"{agent_name}_agent")

        return graph_builder.compile(checkpointer=MemorySaver())

    @property
    def graph(self) -> Any:
        return self._graph


def tools_from_config(config: dict[str, Any]) -> list[BaseTool]:
    """Instantiate custom tools declared in config."""
    out: list[BaseTool] = []
    for spec in config.get("tools") or []:
        if not spec.get("enabled", True):
            continue
        if spec.get("type") != "custom":
            continue
        fn_name = str(spec.get("function") or "")
        base = CUSTOM_TOOL_FNS.get(fn_name)
        if base is None:
            continue
        tool = base.model_copy(deep=False) if hasattr(base, "model_copy") else base
        out.append(tool)
    return out
