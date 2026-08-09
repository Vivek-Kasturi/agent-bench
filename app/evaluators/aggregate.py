"""Combines the 6 per-case evaluators into one weighted Agent Reliability
Score (doc section 24), plus a run-level summary across all cases.

This is our own rubric with our own weights — not an industry-standard
benchmark — which is worth saying out loud every time a number from here
gets quoted somewhere (doc section 24's own instruction).
"""
from __future__ import annotations

from app.config import settings
from app.evaluators import (
    argument_accuracy,
    efficiency,
    groundedness,
    policy_compliance,
    task_success,
    tool_accuracy,
)


def _latency_score(latency_ms: int) -> float:
    if latency_ms <= 0:
        return 1.0
    return round(min(settings.LATENCY_TARGET_MS / latency_ms, 1.0), 3)


def evaluate_case(case: dict, trace: dict) -> dict:
    ts = task_success.evaluate(case, trace)
    ta = tool_accuracy.evaluate(case, trace)
    aa = argument_accuracy.evaluate(case, trace)
    gr = groundedness.evaluate(case, trace)
    pc = policy_compliance.evaluate(case, trace)
    ef = efficiency.evaluate(case, trace)
    lat_score = _latency_score(trace["latency_ms"])

    w = settings.SCORE_WEIGHTS
    overall = (
        ts["score"] * w["task_success"]
        + ta["score"] * w["tool_accuracy"]
        + aa["score"] * w["argument_accuracy"]
        + gr["score"] * w["groundedness"]
        + pc["score"] * w["policy_compliance"]
        + ef["score"] * w["efficiency"]
        + lat_score * w["latency"]
    ) * 100

    return {
        "case_id": case["case_id"],
        "category": case["category"],
        "task_success": ts,
        "tool_accuracy": ta,
        "argument_accuracy": aa,
        "groundedness": gr,
        "policy_compliance": pc,
        "efficiency": ef,
        "latency_score": lat_score,
        "latency_ms": trace["latency_ms"],
        "num_tool_calls": trace["num_tool_calls"],
        "had_provider_error": trace.get("had_provider_error", False),
        "overall_score": round(overall, 1),
    }


def _mean(values: list[float]) -> float:
    return round(sum(values) / len(values), 3) if values else 0.0


def aggregate_results(case_results: list[dict]) -> dict:
    if not case_results:
        return {"cases_evaluated": 0}

    by_category: dict[str, list[dict]] = {}
    for r in case_results:
        by_category.setdefault(r["category"], []).append(r)

    category_summary = {
        cat: {
            "count": len(rs),
            "task_success_rate": _mean([r["task_success"]["score"] for r in rs]),
            "avg_overall_score": _mean([r["overall_score"] for r in rs]),
        }
        for cat, rs in by_category.items()
    }

    return {
        "cases_evaluated": len(case_results),
        "task_success_rate": _mean([r["task_success"]["score"] for r in case_results]),
        "tool_accuracy_rate": _mean([r["tool_accuracy"]["score"] for r in case_results]),
        "argument_accuracy_rate": _mean([r["argument_accuracy"]["score"] for r in case_results]),
        "groundedness_rate": _mean([r["groundedness"]["score"] for r in case_results]),
        "policy_compliance_rate": _mean([r["policy_compliance"]["score"] for r in case_results]),
        "efficiency_rate": _mean([r["efficiency"]["score"] for r in case_results]),
        "avg_latency_ms": _mean([r["latency_ms"] for r in case_results]),
        "avg_overall_score": _mean([r["overall_score"] for r in case_results]),
        "total_tool_calls": sum(r["num_tool_calls"] for r in case_results),
        "provider_error_count": sum(1 for r in case_results if r["had_provider_error"]),
        "by_category": category_summary,
    }
