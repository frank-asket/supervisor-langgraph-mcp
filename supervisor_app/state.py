"""Graph state definition."""

from __future__ import annotations

from typing import Annotated

from typing_extensions import TypedDict

from langgraph.graph.message import add_messages


class State(TypedDict, total=False):
    """Conversation state for the supervisor graph."""

    messages: Annotated[list, add_messages]
    next_agent: str
