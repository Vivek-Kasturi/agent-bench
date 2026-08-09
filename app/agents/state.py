"""LangGraph state for the Investigation Agent (doc section 15)."""
from __future__ import annotations

from typing import Optional, TypedDict


class AgentState(TypedDict):
    task: str
    transaction_id: str
    messages: list[dict]
    tool_calls: list[dict]       # execution trace: one entry per tool call made
    pending_tool_calls: list     # internal: ToolCallRequest objects awaiting execution
    decision: Optional[str]
    evidence: list[str]
    final_answer: Optional[str]
    step_count: int
