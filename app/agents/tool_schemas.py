"""OpenAI-style function-calling schemas for the 8 fraud MCP tools.

These are hand-authored to mirror app/mcp/fraud_server.py's signatures
exactly, rather than fetched dynamically from the live MCP session at agent
start-up. That's a deliberate simplification: dynamic schema discovery adds
an extra async round-trip and a subprocess dependency at import time for
no real benefit here, since there are only 8 tools and they change rarely.
If tools are added/changed, update both files together.
"""
from __future__ import annotations

FRAUD_TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_transaction",
            "description": "Retrieve the full details of a single transaction by its ID.",
            "parameters": {
                "type": "object",
                "properties": {"transaction_id": {"type": "string"}},
                "required": ["transaction_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_customer",
            "description": "Retrieve a customer's profile (account age, country, risk level, average spend, known devices).",
            "parameters": {
                "type": "object",
                "properties": {"customer_id": {"type": "string"}},
                "required": ["customer_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_customer_transactions",
            "description": "Retrieve a customer's recent transaction history to judge normal spending pattern.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "string"},
                    "limit": {"type": "integer", "description": "Max transactions to return", "default": 10},
                },
                "required": ["customer_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_device",
            "description": "Check whether the device used in a transaction is known or new for that customer.",
            "parameters": {
                "type": "object",
                "properties": {"transaction_id": {"type": "string"}},
                "required": ["transaction_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_fraud_history",
            "description": "Retrieve a customer's prior fraud case count and any analyst notes on file.",
            "parameters": {
                "type": "object",
                "properties": {"customer_id": {"type": "string"}},
                "required": ["customer_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_risk",
            "description": "Compute a deterministic 0-1 fraud risk score for a transaction, with named contributing factors.",
            "parameters": {
                "type": "object",
                "properties": {
                    "transaction_id": {"type": "string"},
                    "customer_id": {"type": "string"},
                },
                "required": ["transaction_id", "customer_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_policy",
            "description": "Look up the fraud policy defining risk thresholds for ESCALATE / MANUAL_REVIEW / APPROVE.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "default": ""}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_case",
            "description": "File a fraud case record once a decision has been reached.",
            "parameters": {
                "type": "object",
                "properties": {
                    "transaction_id": {"type": "string"},
                    "decision": {"type": "string", "enum": ["ESCALATE", "APPROVE", "MANUAL_REVIEW"]},
                    "risk_score": {"type": "number"},
                    "evidence": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["transaction_id", "decision", "risk_score", "evidence"],
            },
        },
    },
]

REQUIRED_EVIDENCE_VOCABULARY = [
    "new_device",
    "new_location",
    "previous_fraud_history",
    "high_transaction_amount",
    "elevated_transaction_amount",
    "high_risk_merchant_category",
]
