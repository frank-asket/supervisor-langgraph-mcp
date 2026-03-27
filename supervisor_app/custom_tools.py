"""Built-in demo tools (replace with real backends)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from langchain_core.tools import tool


@tool
def query_metrics(
    promql: str,
    start_time: str = "now-55m",
    end_time: str = "now",
) -> str:
    """Run a Prometheus-style query. Use start_time like 'now-1h'."""
    return (
        f"[demo] query_metrics promql={promql!r} "
        f"range={start_time}..{end_time} → series=42 (stub)"
    )


@tool
def list_metric_names(filter_prefix: str = "") -> str:
    """List available metric names, optionally filtered by prefix."""
    names = ["http_requests_total", "process_cpu_seconds_total", "node_memory_MemAvailable_bytes"]
    if filter_prefix:
        names = [n for n in names if n.startswith(filter_prefix)]
    return "[demo] metrics: " + ", ".join(names)


@tool
def search_logs(
    query: str,
    time_range: str = "now-15m..now",
    limit: int = 50,
) -> str:
    """Search aggregated logs with a simple query string."""
    return (
        f"[demo] search_logs q={query!r} range={time_range} limit={limit} "
        f"→ {min(limit, 3)} sample lines (stub) at {datetime.now(tz=UTC).isoformat()}"
    )


CUSTOM_TOOL_FNS: dict[str, Any] = {
    "query_metrics": query_metrics,
    "list_metric_names": list_metric_names,
    "search_logs": search_logs,
}
