"""Evaluation #2 — Tool selection (doc section 19). Did the agent call the
tools that were actually necessary to investigate this case?"""
from __future__ import annotations


def evaluate(case: dict, trace: dict) -> dict:
    required = set(case["required_tools"])
    used = {s["tool"] for s in trace["steps"] if s["type"] == "tool_call"}

    matched = required & used
    missing = required - used
    score = len(matched) / len(required) if required else 1.0

    return {
        "score": round(score, 3),
        "required": sorted(required),
        "used": sorted(used),
        "matched": sorted(matched),
        "missing": sorted(missing),
    }
