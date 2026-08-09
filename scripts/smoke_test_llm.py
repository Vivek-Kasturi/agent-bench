"""Confirms GroqProvider can actually reach the Groq API and issue a tool
call, before we build a whole agent graph on top of it.

Usage:
    python scripts/smoke_test_llm.py
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.providers.groq import GroqProvider

TOOLS = [{
    "type": "function",
    "function": {
        "name": "get_transaction",
        "description": "Retrieve transaction details by ID",
        "parameters": {
            "type": "object",
            "properties": {"transaction_id": {"type": "string"}},
            "required": ["transaction_id"],
        },
    },
}]


async def main():
    provider = GroqProvider()
    messages = [
        {"role": "system", "content": "You are a fraud investigator. Use tools to look up data before deciding anything."},
        {"role": "user", "content": "Investigate transaction TX00451."},
    ]
    resp = await provider.generate(messages, tools=TOOLS)
    print("model:", provider.model)
    print("finish_reason:", resp.finish_reason)
    print("content:", resp.content)
    print("tool_calls:", resp.tool_calls)
    if resp.tool_calls:
        print("\nSUCCESS: the model correctly chose to call a tool instead of guessing.")
    else:
        print("\nWARNING: the model answered directly without calling a tool — check the prompt/model.")


if __name__ == "__main__":
    asyncio.run(main())
