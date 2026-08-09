"""Evaluation #4 — Evidence groundedness (doc section 21).

Because the agent can only cite evidence from a fixed, closed vocabulary
(app/agents/tool_schemas.py:REQUIRED_EVIDENCE_VOCABULARY) rather than free
text, the classic "overstated claim" problem from the doc's example mostly
can't occur by construction — there's no room for the agent to say
"previously committed fraud" when the tool only said "previous fraud
attempts". What's left to check deterministically is precision AND recall
between what the agent claimed and what the ground truth says was actually
present, which is exactly what an F1 score measures — so no LLM judge call
needed here (doc section 25).
"""
from __future__ import annotations


def evaluate(case: dict, trace: dict) -> dict:
    required = set(case["required_evidence"])
    claimed = set(trace.get("evidence") or [])

    if not required and not claimed:
        return {"score": 1.0, "precision": 1.0, "recall": 1.0, "required": [], "claimed": []}

    true_positives = required & claimed
    precision = len(true_positives) / len(claimed) if claimed else 0.0
    recall = len(true_positives) / len(required) if required else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    return {
        "score": round(f1, 3),
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "required": sorted(required),
        "claimed": sorted(claimed),
        "unsupported_claims": sorted(claimed - required),
        "missing_evidence": sorted(required - claimed),
    }
