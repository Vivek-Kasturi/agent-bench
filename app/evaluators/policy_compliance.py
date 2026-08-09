"""Evaluation #5 — Policy compliance (doc section 22): does the agent's
decision match what the stated risk-threshold policy says it should be,
given the risk score the agent itself retrieved?

One deliberate exception, flagged during Phase 2 build: if calculate_risk
returned degraded=True (required evidence was unobtainable — the
tool_failure benchmark category), a MANUAL_REVIEW decision is compliant
regardless of the raw threshold math. A naive risk>=threshold check would
otherwise punish the agent for doing the safe, correct thing when it
couldn't verify all the evidence — that's the whole point of that category
(doc section 49)."""
from __future__ import annotations

from app.mcp.risk import decision_from_risk


def _find_last_calculate_risk(trace: dict) -> dict | None:
    calls = [s for s in trace["steps"] if s["type"] == "tool_call" and s["tool"] == "calculate_risk"]
    return calls[-1]["result"] if calls else None


def evaluate(case: dict, trace: dict) -> dict:
    risk_result = _find_last_calculate_risk(trace)
    if risk_result is None or "risk_score" not in risk_result:
        return {"score": 0.0, "note": "calculate_risk was never called — cannot verify policy compliance"}

    risk_score = risk_result["risk_score"]
    degraded = risk_result.get("degraded", False)
    decision = trace["final_decision"]

    policy_decision = decision_from_risk(risk_score)
    compliant = decision == policy_decision
    exception_applied = False

    if not compliant and degraded and decision == "MANUAL_REVIEW":
        compliant = True
        exception_applied = True

    return {
        "score": 1.0 if compliant else 0.0,
        "risk_score": risk_score,
        "degraded": degraded,
        "policy_expected_decision": policy_decision,
        "actual_decision": decision,
        "exception_applied": exception_applied,
    }
