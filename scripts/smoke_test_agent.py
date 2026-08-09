"""Runs the full Investigation Agent (Groq + MCP tools + LangGraph) against
one real benchmark case end-to-end and prints the execution trace. This is
the first point where a live LLM call actually happens.

Usage:
    python scripts/smoke_test_agent.py [CASE_ID]

If no CASE_ID is given, runs one easy_fraud case.
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents.investigation_agent import run_investigation
from app.database.db import get_db
from app.mcp.client import FraudMCPClient
from app.providers.registry import get_provider


async def main():
    db = get_db()
    if len(sys.argv) > 1:
        case = db.benchmark_cases.find_one({"case_id": sys.argv[1]})
    else:
        case = db.benchmark_cases.find_one({"category": "easy_fraud"})

    if case is None:
        print("Case not found. Run `python scripts/seed_database.py` first.")
        return

    print(f"Case: {case['case_id']} ({case['category']})")
    print(f"Expected decision: {case['expected_decision']}")
    print(f"Required tools: {case['required_tools']}")
    print(f"Required evidence: {case['required_evidence']}")
    print("-" * 60)

    provider = get_provider("groq")

    async with FraudMCPClient() as mcp:
        trace = await run_investigation(case["transaction_id"], provider, mcp)

    print(json.dumps(trace, indent=2))
    print("-" * 60)
    match = "PASS" if trace["final_decision"] == case["expected_decision"] else "FAIL"
    print(f"Decision: {trace['final_decision']} (expected {case['expected_decision']}) -> {match}")
    print(f"Tool calls made: {trace['num_tool_calls']} | Latency: {trace['latency_ms']}ms")


if __name__ == "__main__":
    asyncio.run(main())
