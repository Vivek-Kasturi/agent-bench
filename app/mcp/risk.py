"""Single source of truth for risk scoring and policy decisions.

Both the calculate_risk MCP tool and the synthetic-case generator import
this module, so the ground-truth labels attached to each benchmark case are
guaranteed to be internally consistent with what the tool will actually
compute at run time — there is no separate "fake" answer key.
"""
from __future__ import annotations

from app.config import settings

HIGH_RISK_MERCHANT_CATEGORIES = {"electronics", "gift_cards", "crypto", "jewelry"}


def calculate_risk_score(transaction: dict, customer: dict, fraud_history_available: bool = True):
    """Deterministic, explainable risk score in [0, 1]. Every contributing
    factor is named so the evaluation engine can check groundedness against
    it later (doc section 21).

    fraud_history_available=False simulates the same upstream outage that
    makes check_fraud_history fail for tool_failure benchmark cases: the
    previous_fraud_history factor becomes unobtainable everywhere, not just
    in the one tool call, which is what actually forces a MANUAL_REVIEW
    default rather than a confident (and possibly wrong) decision.
    """
    score = 0.0
    factors: list[str] = []

    if transaction.get("is_new_device"):
        score += 0.20
        factors.append("new_device")
    if transaction.get("is_new_location"):
        score += 0.15
        factors.append("new_location")

    prior_fraud = customer.get("previous_fraud_cases", 0)
    if fraud_history_available and prior_fraud > 0:
        score += min(prior_fraud, 3) * 0.08
        factors.append("previous_fraud_history")

    avg = customer.get("average_transaction_amount") or 1
    amount = transaction.get("amount", 0)
    ratio = amount / avg
    if ratio > 3:
        score += 0.20
        factors.append("high_transaction_amount")
    elif ratio > 1.5:
        score += 0.08
        factors.append("elevated_transaction_amount")

    if transaction.get("merchant_category") in HIGH_RISK_MERCHANT_CATEGORIES:
        score += 0.08
        factors.append("high_risk_merchant_category")

    return round(min(score, 1.0), 2), factors


def decision_from_risk(risk: float) -> str:
    if risk >= settings.RISK_ESCALATE_THRESHOLD:
        return "ESCALATE"
    if risk < settings.RISK_APPROVE_THRESHOLD:
        return "APPROVE"
    return "MANUAL_REVIEW"
