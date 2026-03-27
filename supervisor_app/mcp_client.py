"""Minimal MCP-over-HTTP JSON-RPC client (tools/list, tools/call)."""

from __future__ import annotations

import json
from typing import Any

import httpx


class MCPHTTPError(RuntimeError):
    """Raised when the MCP server returns an error payload."""


class MCPHTTPClient:
    """Synchronous JSON-RPC client for stateless MCP HTTP endpoints."""

    def __init__(self, base_url: str, headers: dict[str, str] | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.headers = {"Content-Type": "application/json", **(headers or {})}

    def call(self, method: str, params: dict[str, Any] | None = None) -> Any:
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": method,
            "params": params or {},
        }
        with httpx.Client(timeout=120.0) as client:
            response = client.post(self.base_url, json=payload, headers=self.headers)
            response.raise_for_status()
            body = response.json()
        if "error" in body:
            raise MCPHTTPError(json.dumps(body["error"]))
        return body.get("result")
