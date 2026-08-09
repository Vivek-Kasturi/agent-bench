"""Evaluation #1 — Task success (doc section 18). The simplest and highest
weighted check: did the agent reach the correct final decision?"""
from __future__ import annotations


def evaluate(case: dict, trace: dict) -> dict:
    expected = case["expected_decision"]
    actual = trace["final_decision"]
    passed = expected == actual
    return {
        "score": 1.0 if passed else 0.0,
        "expected": expected,
        "actual": actual,
        "passed": passed,
    }
