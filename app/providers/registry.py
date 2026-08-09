"""Single place that knows how to construct a provider by name. The agent
and benchmark runner call get_provider("groq") etc. — never import a
concrete provider class directly."""
from __future__ import annotations

from app.providers.base import ModelProvider


def get_provider(name: str) -> ModelProvider:
    name = name.lower()
    if name == "groq":
        from app.providers.groq import GroqProvider

        return GroqProvider()
    if name == "gemini":
        from app.providers.gemini import GeminiProvider

        return GeminiProvider()
    if name == "claude":
        from app.providers.claude import ClaudeProvider

        return ClaudeProvider()
    raise ValueError(f"Unknown model provider: {name!r}")
