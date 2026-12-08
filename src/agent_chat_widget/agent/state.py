"""LangGraph state definition for the multi-agent chat widget."""

from __future__ import annotations

from typing import Annotated, Literal
from typing_extensions import TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """Shared state passed across triage, KB agent, and action agent nodes."""

    messages: Annotated[list[AnyMessage], add_messages]
    category: Literal["kb", "action"]
    customer_id: str
    thread_id: str
