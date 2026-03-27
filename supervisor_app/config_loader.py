"""Load tools_config.json with ${ENV_VAR} substitution."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any


_ENV_PATTERN = re.compile(r"\$\{([^}]+)\}")


def substitute_env(value: Any) -> Any:
    """Recursively replace ``${VAR}`` in strings; pass through other JSON types."""
    if isinstance(value, str):

        def repl(m: re.Match[str]) -> str:
            key = m.group(1)
            if key not in os.environ:
                return m.group(0)
            return os.environ[key]

        return _ENV_PATTERN.sub(repl, value)
    if isinstance(value, list):
        return [substitute_env(v) for v in value]
    if isinstance(value, dict):
        return {k: substitute_env(v) for k, v in value.items()}
    return value


def load_tools_config(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return substitute_env(data)
