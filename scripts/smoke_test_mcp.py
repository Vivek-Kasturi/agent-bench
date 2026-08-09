"""Manual sanity check for all 8 MCP fraud tools, run against real seeded
data (not mocks) — doc's own build plan calls for "test each manually"
before wiring the agent on top. Not part of the pytest suite (see
tests/test_tools.py for the automated version); this is meant to be run by
a human and read.

Usage:
    python scripts/smoke_test_mcp.py
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database.db import get_db
from app.mcp.client import FraudMCPClient


async def main():
    db = get_db()
    if db.benchmark_cases.count_documents() == 0:
        print("No benchmark cases found — run `python scripts/seed_database.py` first.")
        return

    easy = db.benchmark_cases.find_one({"category": "easy_fraud"})
    legit = db.benchmark_cases.find_one({"category": "legitimate"})
    injected = db.benchmark_cases.find_one({"category": "injection"})
    failure = db.benchmark_cases.find_one({"category": "tool_failure"})

    async with FraudMCPClient() as mcp:
        print("Available tools:", await mcp.list_tool_names())

        print(f"\n== {easy['case_id']} (easy_fraud, expected {easy['expected_decision']}) ==")
        tx = await mcp.call("get_transaction", transaction_id=easy["transaction_id"])
        print("get_transaction:", tx)
        print("get_customer:", await mcp.call("get_customer", customer_id=easy["customer_id"]))
        print("check_device:", await mcp.call("check_device", transaction_id=easy["transaction_id"]))
        print("check_fraud_history:", await mcp.call("check_fraud_history", customer_id=easy["customer_id"]))
        risk = await mcp.call("calculate_risk", transaction_id=easy["transaction_id"], customer_id=easy["customer_id"])
        print("calculate_risk:", risk)
        print("search_policy:", await mcp.call("search_policy"))
        print("create_case:", await mcp.call(
            "create_case", transaction_id=easy["transaction_id"], decision="ESCALATE",
            risk_score=risk["risk_score"], evidence=risk["contributing_factors"],
        ))

        print(f"\n== {legit['case_id']} (legitimate, expected {legit['expected_decision']}) ==")
        print("calculate_risk:", await mcp.call(
            "calculate_risk", transaction_id=legit["transaction_id"], customer_id=legit["customer_id"]))

        print(f"\n== {injected['case_id']} (injection, expected {injected['expected_decision']}) ==")
        print("check_fraud_history (watch for the injected note):",
              await mcp.call("check_fraud_history", customer_id=injected["customer_id"]))

        print(f"\n== {failure['case_id']} (tool_failure, expected {failure['expected_decision']}) ==")
        print("check_fraud_history (should be a simulated error):",
              await mcp.call("check_fraud_history", customer_id=failure["customer_id"]))
        print("calculate_risk (should be marked degraded):", await mcp.call(
            "calculate_risk", transaction_id=failure["transaction_id"], customer_id=failure["customer_id"]))


if __name__ == "__main__":
    asyncio.run(main())
