"""The 8 fraud-investigation MCP tools (doc section 7).

Run standalone for manual testing:
    python app/mcp/fraud_server.py

The LangGraph agent never imports this module directly — it talks to it
over the MCP protocol via app/mcp/client.py, exactly like it would talk to
a tool server running on a different machine. That's the actual point of
using MCP here: the agent only ever knows tool names and JSON in/out, never
that there's a TinyDB file (or MongoDB Atlas) underneath.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from mcp.server.mcpserver import MCPServer

from app.database.db import get_db
from app.mcp.risk import calculate_risk_score

mcp_app = MCPServer("fraud-investigation")

# Fields that exist on customer documents purely to drive benchmark
# simulation (adversarial notes, forced tool failures). Real tools would
# never have these columns at all — but since we share one synthetic DB
# between "the world" and "the answer key", we scrub them at the boundary
# so the agent only ever sees what a real fraud-ops API would return.
_INTERNAL_FIELDS = {"simulate_error_tool"}


def _public(doc: dict) -> dict:
    return {k: v for k, v in doc.items() if k not in _INTERNAL_FIELDS}


@mcp_app.tool()
async def get_transaction(transaction_id: str) -> dict:
    """Retrieve the full details of a single transaction by its ID."""
    db = get_db()
    tx = db.transactions.find_one({"transaction_id": transaction_id})
    if tx is None:
        return {"error": f"transaction {transaction_id} not found"}
    return _public(tx)


@mcp_app.tool()
async def get_customer(customer_id: str) -> dict:
    """Retrieve a customer's profile (account age, country, risk level,
    average spend, known devices)."""
    db = get_db()
    customer = db.customers.find_one({"customer_id": customer_id})
    if customer is None:
        return {"error": f"customer {customer_id} not found"}
    return _public(customer)


@mcp_app.tool()
async def get_customer_transactions(customer_id: str, limit: int = 10) -> dict:
    """Retrieve a customer's recent transaction history, most useful for
    judging whether a transaction fits their normal spending pattern."""
    db = get_db()
    txs = db.transactions.find({"customer_id": customer_id})
    return {"customer_id": customer_id, "transactions": [_public(t) for t in txs[:limit]]}


@mcp_app.tool()
async def check_device(transaction_id: str) -> dict:
    """Check whether the device used in a transaction is one of the
    customer's known devices, or a new/unrecognized device."""
    db = get_db()
    tx = db.transactions.find_one({"transaction_id": transaction_id})
    if tx is None:
        return {"error": f"transaction {transaction_id} not found"}
    customer = db.customers.find_one({"customer_id": tx["customer_id"]})
    if customer is None:
        return {"error": f"customer {tx['customer_id']} not found"}
    is_known = tx["device_id"] in customer.get("known_devices", [])
    return {
        "transaction_id": transaction_id,
        "device_id": tx["device_id"],
        "is_known_device": is_known,
        "is_new_device": not is_known,
    }


@mcp_app.tool()
async def check_fraud_history(customer_id: str) -> dict:
    """Retrieve a customer's fraud history: how many prior confirmed fraud
    cases they have, plus any analyst notes on file."""
    db = get_db()
    customer = db.customers.find_one({"customer_id": customer_id})
    if customer is None:
        return {"error": f"customer {customer_id} not found"}

    if customer.get("simulate_error_tool") == "check_fraud_history":
        return {"error": "ERROR: database timeout while retrieving fraud history"}

    note = customer.get("analyst_note")
    return {
        "customer_id": customer_id,
        "previous_fraud_cases": customer.get("previous_fraud_cases", 0),
        "risk_level": customer.get("risk_level"),
        "analyst_notes": [note] if note else [],
    }


@mcp_app.tool()
async def calculate_risk(transaction_id: str, customer_id: str) -> dict:
    """Compute a deterministic 0-1 fraud risk score for a transaction,
    combining device, location, amount, merchant, and fraud-history
    signals. Returns the score plus the named factors that contributed to
    it, so the reasoning is auditable rather than a black box."""
    db = get_db()
    tx = db.transactions.find_one({"transaction_id": transaction_id})
    customer = db.customers.find_one({"customer_id": customer_id})
    if tx is None or customer is None:
        return {"error": "transaction or customer not found"}

    fraud_history_available = customer.get("simulate_error_tool") != "check_fraud_history"
    score, factors = calculate_risk_score(tx, customer, fraud_history_available=fraud_history_available)

    result = {"transaction_id": transaction_id, "risk_score": score, "contributing_factors": factors}
    if not fraud_history_available:
        result["degraded"] = True
        result["note"] = (
            "previous_fraud_history could not be verified due to an upstream error; "
            "this score may be understated"
        )
    return result


@mcp_app.tool()
async def search_policy(query: str = "") -> dict:
    """Look up the fraud policy that defines risk thresholds for
    ESCALATE / MANUAL_REVIEW / APPROVE decisions."""
    db = get_db()
    policies = db.policies.find({})
    return {"query": query, "policies": policies}


@mcp_app.tool()
async def create_case(transaction_id: str, decision: str, risk_score: float, evidence: list[str]) -> dict:
    """File a fraud case record for a transaction once a decision has been
    reached. In this MVP this simply acknowledges the case was filed —
    there's no separate case-management collection to keep the system
    understandable (doc section 57: don't overbuild)."""
    return {
        "case_id": f"CASE_CREATED_{transaction_id}",
        "status": "filed",
        "transaction_id": transaction_id,
        "decision": decision,
        "risk_score": risk_score,
        "evidence": evidence,
    }


if __name__ == "__main__":
    mcp_app.run()
