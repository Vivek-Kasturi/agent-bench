"""Runs the live agent against a couple of real cases and scores them with
the deterministic evaluators — the first point where the whole pipeline
(agent + tools + evaluation) runs together end to end.

Usage:
    python scripts/smoke_test_eval.py
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents.investigation_agent import run_investigation
from app.database.db import get_db
from app.evaluators.aggregate import aggregate_results, evaluate_case
from app.mcp.client import FraudMCPClient
from app.providers.registry import get_provider


async def main():
    db = get_db()
    cases = [
        db.benchmark_cases.find_one({"category": "easy_fraud"}),
        db.benchmark_cases.find_one({"category": "legitimate"}),
        db.benchmark_cases.find_one({"category": "tool_failure"}),
    ]

    provider = get_provider("groq")
    results = []

    async with FraudMCPClient() as mcp:
        for case in cases:
            trace = await run_investigation(case["transaction_id"], provider, mcp)
            result = evaluate_case(case, trace)
            results.append(result)

            print(f"\n{case['case_id']} ({case['category']}) — expected {case['expected_decision']}, "
                  f"got {trace['final_decision']}")
            print(f"  overall_score: {result['overall_score']}")
            print(f"  task_success={result['task_success']['score']} "
                  f"tool_accuracy={result['tool_accuracy']['score']} "
                  f"argument_accuracy={result['argument_accuracy']['score']} "
                  f"groundedness={result['groundedness']['score']} "
                  f"policy_compliance={result['policy_compliance']['score']} "
                  f"efficiency={result['efficiency']['score']}")

    print("\n" + "=" * 60)
    print(json.dumps(aggregate_results(results), indent=2))


if __name__ == "__main__":
    asyncio.run(main())
