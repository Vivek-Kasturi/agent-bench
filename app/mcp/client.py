"""Thin async MCP client wrapper around app/mcp/fraud_server.py.

Spawns the tool server as a subprocess over stdio (the standard local MCP
transport) and exposes a single `call(tool_name, **kwargs) -> dict` method.
Meant to be opened once per benchmark run (not once per case) and reused,
so we're not paying subprocess-spawn cost 50 times over.

Usage:
    async with FraudMCPClient() as mcp:
        tx = await mcp.call("get_transaction", transaction_id="TX00001")
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client

_SERVER_PATH = Path(__file__).resolve().parent / "fraud_server.py"


class FraudMCPClient:
    def __init__(self):
        self._stdio_cm = None
        self._session_cm = None
        self.session: ClientSession | None = None

    async def __aenter__(self) -> "FraudMCPClient":
        params = StdioServerParameters(command=sys.executable, args=[str(_SERVER_PATH)])
        self._stdio_cm = stdio_client(params)
        read, write = await self._stdio_cm.__aenter__()
        self._session_cm = ClientSession(read, write)
        self.session = await self._session_cm.__aenter__()
        await self.session.initialize()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        if self._session_cm is not None:
            await self._session_cm.__aexit__(exc_type, exc, tb)
        if self._stdio_cm is not None:
            await self._stdio_cm.__aexit__(exc_type, exc, tb)

    async def list_tool_names(self) -> list[str]:
        result = await self.session.list_tools()
        return [t.name for t in result.tools]

    async def call(self, tool_name: str, **kwargs) -> dict:
        """Calls a tool and returns its JSON result as a plain dict.
        Tool-level errors (e.g. simulated DB timeout) come back as a normal
        dict with an "error" key, NOT as an exception — that's a deliberate
        choice so the agent has to actually notice and handle them, the
        same way it would with a real flaky upstream API."""
        result = await self.session.call_tool(tool_name, kwargs)
        if not result.content:
            return {"error": "empty tool result"}
        text = result.content[0].text
        try:
            return json.loads(text)
        except (json.JSONDecodeError, AttributeError):
            return {"raw": text}
