"""Model-provider abstraction (doc section 26). The agent graph only ever
talks to this interface — swapping Groq for Claude, Gemini, or anything
else later is a new file here, not a change to app/agents/*."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class ToolCallRequest:
    id: str
    name: str
    arguments: dict


@dataclass
class ModelResponse:
    content: str | None
    tool_calls: list[ToolCallRequest] = field(default_factory=list)
    finish_reason: str = "stop"
    raw: Any = None


class ModelProvider(Protocol):
    name: str

    async def generate(
        self, messages: list[dict], tools: list[dict] | None = None
    ) -> ModelResponse: ...
