"""Loads the synthetic world (customers, transactions, policies, benchmark
cases) into whichever DB backend is active (local file store by default,
MongoDB Atlas once MONGODB_URI is set). Idempotent — safe to re-run."""
from __future__ import annotations

import sys
from pathlib import Path

# Make this runnable as a plain `python scripts/seed_database.py` from
# anywhere, without needing PYTHONPATH set or -m invocation.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database.db import get_db
from scripts.generate_cases import generate_world


def seed(reset: bool = True):
    world = generate_world()
    db = get_db()

    if reset:
        for name in ("customers", "transactions", "policies", "benchmark_cases",
                     "benchmark_runs", "agent_executions", "tool_calls", "evaluations"):
            getattr(db, name).delete_many({})

    db.customers.insert_many(world["customers"])
    db.transactions.insert_many(world["transactions"])
    db.policies.insert_many(world["policies"])
    db.benchmark_cases.insert_many(world["benchmark_cases"])

    print(f"[seed_database] backend = {db.backend}")
    print(f"  customers:        {db.customers.count_documents()}")
    print(f"  transactions:     {db.transactions.count_documents()}")
    print(f"  policies:         {db.policies.count_documents()}")
    print(f"  benchmark_cases:  {db.benchmark_cases.count_documents()}")


if __name__ == "__main__":
    seed()
