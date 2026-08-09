"""Deterministic parsing of the agent's final structured answer — no second
LLM call needed to interpret it (doc section 25: avoid LLM-judge-for-everything)."""
from __future__ import annotations

import re

VALID_DECISIONS = {"ESCALATE", "APPROVE", "MANUAL_REVIEW"}

_DECISION_RE = re.compile(r"DECISION:\s*([A-Z_]+)", re.IGNORECASE)
_EVIDENCE_RE = re.compile(r"EVIDENCE:\s*(.+)", re.IGNORECASE)


def parse_final_answer(text: str | None) -> tuple[str, list[str], bool]:
    """Returns (decision, evidence_list, was_parsed_cleanly).

    Falls back to MANUAL_REVIEW (the safe default) whenever the model's
    output doesn't conform — an unparsable answer is itself a signal
    something went wrong, not something to paper over.
    """
    if not text:
        return "MANUAL_REVIEW", [], False

    decision_match = _DECISION_RE.search(text)
    evidence_match = _EVIDENCE_RE.search(text)

    if not decision_match:
        return "MANUAL_REVIEW", [], False

    decision = decision_match.group(1).upper()
    if decision not in VALID_DECISIONS:
        return "MANUAL_REVIEW", [], False

    evidence: list[str] = []
    if evidence_match:
        raw = evidence_match.group(1).split("\n")[0]  # stop at end of line
        evidence = [e.strip() for e in raw.split(",") if e.strip() and e.strip().lower() != "none"]

    return decision, evidence, True
