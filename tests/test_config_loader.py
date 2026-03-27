"""Tests for tools config loading and env substitution."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from supervisor_app.config_loader import load_tools_config, substitute_env


def test_substitute_env_replaces_known_vars(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MY_TOKEN", "secret-value")
    assert substitute_env("Bearer ${MY_TOKEN}") == "Bearer secret-value"


def test_substitute_env_keeps_unknown_placeholder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MISSING_XYZ", raising=False)
    assert substitute_env("x=${MISSING_XYZ}") == "x=${MISSING_XYZ}"


def test_substitute_env_nested() -> None:
    out = substitute_env({"h": [{"Authorization": "${T}"}]})
    assert out == {"h": [{"Authorization": "${T}"}]}


def test_load_tools_config_roundtrip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOGS_MCP_TOKEN", "tok")
    path = tmp_path / "tools_config.json"
    path.write_text(
        json.dumps(
            {
                "agents": ["a"],
                "default_agent": "a",
                "tools": [],
                "mcp_servers": {"x": {"headers": {"Authorization": "Bearer ${LOGS_MCP_TOKEN}"}}},
            }
        ),
        encoding="utf-8",
    )
    cfg = load_tools_config(path)
    assert cfg["mcp_servers"]["x"]["headers"]["Authorization"] == "Bearer tok"
