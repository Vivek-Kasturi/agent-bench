"""Groq provider — free tier, OpenAI-compatible API. This is the primary
model for AgentBench (per user decision: no Gemini key, Claude subscription
!= API access, Groq is free and fast).

Groq's Llama models occasionally emit a malformed inline
`<function=name>{...}</function>` block instead of a proper structured tool
call, which the API rejects with a 400 tool_use_failed error. This is a
known reliability quirk of open-weight function-calling, not a bug in this
code — so generate() retries a few times (a re-sampled generation is often
well-formed) before giving up and raising, so the caller can decide how to
degrade gracefully instead of the whole process crashing.

Second reliability issue found running the real benchmark: Groq's free tier
for llama-3.3-70b-versatile caps out around 30 requests/minute. A 50-case
benchmark at ~5 calls/case is ~250 calls — comfortably over that limit if
fired without pacing, which produces 429s that look like "the agent failed"
but are actually just API throttling contaminating the scores. _RateLimiter
below proactively paces requests under the cap, and generate() gives 429s a
longer, dedicated backoff separate from the short retry used for malformed
tool-call generations.
"""
from __future__ import annotations

import asyncio
import json
import time
from collections import deque

from openai import AsyncOpenAI, RateLimitError

from app.config import settings
from app.providers.base import ModelResponse, ToolCallRequest

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 1.0
RATE_LIMIT_BACKOFF_SECONDS = 8.0

# Conservative vs. Groq's observed ~30 RPM free-tier cap for this model.
# Shared at module level (not per-instance) since the cap is per API key,
# and every GroqProvider() in a process shares the same key.
MAX_REQUESTS_PER_MINUTE = 25


class _SlidingWindowRateLimiter:
    def __init__(self, max_per_minute: int):
        self.max_per_minute = max_per_minute
        self._timestamps: deque[float] = deque()
        self._lock = asyncio.Lock()

    async def acquire(self):
        async with self._lock:
            now = time.monotonic()
            while self._timestamps and now - self._timestamps[0] > 60:
                self._timestamps.popleft()
            if len(self._timestamps) >= self.max_per_minute:
                wait = 60 - (now - self._timestamps[0]) + 0.05
                await asyncio.sleep(max(wait, 0))
                now = time.monotonic()
                while self._timestamps and now - self._timestamps[0] > 60:
                    self._timestamps.popleft()
            self._timestamps.append(now)


_rate_limiter = _SlidingWindowRateLimiter(MAX_REQUESTS_PER_MINUTE)


class GroqProvider:
    name = "groq"

    def __init__(self, model: str | None = None, api_key: str | None = None):
        self.model = model or settings.GROQ_MODEL
        api_key = api_key or settings.GROQ_API_KEY
        if not api_key:
            raise RuntimeError(
                "GROQ_API_KEY is not set. Add it to .env (see .env.example)."
            )
        self._client = AsyncOpenAI(base_url=GROQ_BASE_URL, api_key=api_key)

    async def generate(self, messages: list[dict], tools: list[dict] | None = None) -> ModelResponse:
        kwargs: dict = {"model": self.model, "messages": messages, "temperature": settings.GROQ_TEMPERATURE}
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        last_error: Exception | None = None
        for attempt in range(1, MAX_RETRIES + 1):
            await _rate_limiter.acquire()
            try:
                response = await self._client.chat.completions.create(**kwargs)
                return self._parse(response)
            except RateLimitError as e:
                last_error = e
                if attempt < MAX_RETRIES:
                    await asyncio.sleep(RATE_LIMIT_BACKOFF_SECONDS * attempt)
            except Exception as e:  # noqa: BLE001 - deliberately broad, see module docstring
                last_error = e
                if attempt < MAX_RETRIES:
                    await asyncio.sleep(RETRY_BACKOFF_SECONDS * attempt)

        raise last_error

    def _parse(self, response) -> ModelResponse:
        choice = response.choices[0]
        message = choice.message

        tool_calls = []
        for tc in (message.tool_calls or []):
            try:
                args = json.loads(tc.function.arguments) if tc.function.arguments else {}
            except json.JSONDecodeError:
                args = {}
            tool_calls.append(ToolCallRequest(id=tc.id, name=tc.function.name, arguments=args))

        return ModelResponse(
            content=message.content,
            tool_calls=tool_calls,
            finish_reason=choice.finish_reason,
            raw=response,
        )
