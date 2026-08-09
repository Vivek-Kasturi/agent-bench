"""Placeholder Gemini provider (doc originally specced Gemini as primary;
swapped to Groq per user's own free-tier access). Same ModelProvider shape
as GroqProvider — filling this in later is additive, not a rewrite."""
from __future__ import annotations

from app.config import settings
from app.providers.base import ModelResponse


class GeminiProvider:
    name = "gemini"

    def __init__(self, model: str = "gemini-2.5-flash", api_key: str | None = None):
        self.model = model
        self.api_key = api_key or settings.GEMINI_API_KEY
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is not set.")

    async def generate(self, messages: list[dict], tools: list[dict] | None = None) -> ModelResponse:
        raise NotImplementedError(
            "GeminiProvider is a placeholder — implement using google-genai "
            "if/when a Gemini key becomes available. GroqProvider is the "
            "active default; see app/providers/registry.py."
        )
