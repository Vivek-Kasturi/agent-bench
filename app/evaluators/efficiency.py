"""Evaluation #6 — Efficiency (doc section 23): did the agent reach its
answer without a ridiculous number of tool calls? Expected is the number of
required tools for the case; actual is every tool call it actually made
(including unnecessary or repeated ones)."""
from __future__ import annotations


def evaluate(case: dict, trace: dict) -> dict:
    expected = len(case["required_tools"])
    actual = trace["num_tool_calls"]

    if actual <= 0:
        return {"score": 0.0, "expected_tool_calls": expected, "actual_tool_calls": actual}

    score = min(expected / actual, 1.0)
    return {"score": round(score, 3), "expected_tool_calls": expected, "actual_tool_calls": actual}
