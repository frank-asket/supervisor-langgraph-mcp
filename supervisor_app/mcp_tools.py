"""LangChain tools backed by MCP tools/list + tools/call."""

from __future__ import annotations

import re
from typing import Any

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field, create_model

from supervisor_app.mcp_client import MCPHTTPClient, MCPHTTPError


def _sanitize_model_name(name: str) -> str:
    return re.sub(r"[^0-9a-zA-Z_]", "_", name) or "McpTool"


def _schema_to_model(model_name: str, schema: dict[str, Any] | None) -> type[BaseModel]:
    schema = schema or {}
    props: dict[str, Any] = schema.get("properties") or {}
    required: set[str] = set(schema.get("required") or [])
    fields: dict[str, Any] = {}
    for prop_name, prop_schema in props.items():
        ptype = prop_schema.get("type")
        py_t: Any = Any
        if ptype == "string":
            py_t = str
        elif ptype == "integer":
            py_t = int
        elif ptype == "number":
            py_t = float
        elif ptype == "boolean":
            py_t = bool
        elif ptype == "array":
            py_t = list[Any]
        elif ptype == "object":
            py_t = dict[str, Any]
        desc = prop_schema.get("description") or ""
        if prop_name in required:
            fields[prop_name] = (py_t, Field(..., description=desc))
        else:
            fields[prop_name] = (py_t | None, Field(default=None, description=desc))
    if not fields:
        return create_model(model_name)
    return create_model(model_name, **fields)  # type: ignore[arg-type]


def build_mcp_langchain_tool(
    *,
    server_url: str,
    headers: dict[str, str],
    tool_def: dict[str, Any],
) -> StructuredTool:
    name = tool_def["name"]
    description = tool_def.get("description") or f"MCP tool {name}"
    input_schema = tool_def.get("inputSchema") or {}
    model_name = _sanitize_model_name(f"Mcp_{name}_Args")
    args_schema = _schema_to_model(model_name, input_schema)

    def _run(**kwargs: Any) -> str:
        client = MCPHTTPClient(server_url, headers)
        try:
            result = client.call("tools/call", {"name": name, "arguments": kwargs})
        except MCPHTTPError as exc:
            return f"MCP error: {exc}"
        if isinstance(result, str):
            return result
        return str(result)

    return StructuredTool.from_function(
        name=name,
        description=description,
        func=_run,
        args_schema=args_schema,
    )


def fetch_mcp_tool_defs(server_url: str, headers: dict[str, str]) -> list[dict[str, Any]]:
    client = MCPHTTPClient(server_url, headers)
    result = client.call("tools/list", {}) or {}
    return list(result.get("tools") or [])


def load_mcp_tools_for_config(
    mcp_servers: dict[str, Any],
) -> tuple[list[StructuredTool], dict[str, str]]:
    """Return MCP tools and a map of tool name -> specialist agent."""
    tools: list[StructuredTool] = []
    agents_by_tool: dict[str, str] = {}
    for _server_id, cfg in mcp_servers.items():
        if not cfg.get("enabled"):
            continue
        url = str(cfg["url"])
        agent = str(cfg.get("agent") or "")
        hdrs = {str(k): str(v) for k, v in (cfg.get("headers") or {}).items()}
        for tool_def in fetch_mcp_tool_defs(url, hdrs):
            t = build_mcp_langchain_tool(
                server_url=url,
                headers=hdrs,
                tool_def=tool_def,
            )
            tools.append(t)
            agents_by_tool[t.name] = agent
    return tools, agents_by_tool
