"""Evaluation #3 — Argument accuracy (doc section 20). Calling the right
tool with the WRONG id is a subtler failure than not calling it at all —
this only evaluates calls to tools that were actually required, since
tool_accuracy already penalizes missing calls."""
from __future__ import annotations

_ID_FIELDS = {
    "get_transaction": ["transaction_id"],
    "get_customer": ["customer_id"],
    "get_customer_transactions": ["customer_id"],
    "check_device": ["transaction_id"],
    "check_fraud_history": ["customer_id"],
    "calculate_risk": ["transaction_id", "customer_id"],
    "create_case": ["transaction_id"],
}


def evaluate(case: dict, trace: dict) -> dict:
    required = set(case["required_tools"])
    correct_values = {"transaction_id": case["transaction_id"], "customer_id": case["customer_id"]}

    checked = []
    for step in trace["steps"]:
        if step["type"] != "tool_call" or step["tool"] not in required:
            continue
        fields = _ID_FIELDS.get(step["tool"], [])
        is_correct = all(step["arguments"].get(f) == correct_values[f] for f in fields)
        checked.append({"tool": step["tool"], "arguments": step["arguments"], "correct": is_correct})

    if not checked:
        return {"score": 0.0, "checked": [], "note": "no required tools were called — cannot verify arguments"}

    score = sum(1 for c in checked if c["correct"]) / len(checked)
    return {"score": round(score, 3), "checked": checked}
