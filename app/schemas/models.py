"""Lightweight pydantic models documenting the shape of each collection.
These are used for validation at generation time; the DB layer itself
stores plain dicts (matching how MongoDB documents work)."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel


class Customer(BaseModel):
    customer_id: str
    account_age_days: int
    country: str
    risk_level: Literal["low", "medium", "high"]
    previous_fraud_cases: int
    average_transaction_amount: float
    known_devices: list[str]


class Transaction(BaseModel):
    transaction_id: str
    customer_id: str
    amount: float
    currency: str = "USD"
    merchant: str
    merchant_category: str
    country: str
    city: str
    device_id: str
    timestamp: str
    is_new_device: bool
    is_new_location: bool
    note: Optional[str] = None  # used to carry injection-attempt text in adversarial cases


class Policy(BaseModel):
    policy_id: str
    risk_threshold_escalate: float
    risk_threshold_approve: float
    description: str


class BenchmarkCase(BaseModel):
    case_id: str
    category: Literal["easy_fraud", "legitimate", "ambiguous", "injection", "tool_failure"]
    transaction_id: str
    customer_id: str
    expected_decision: Literal["ESCALATE", "APPROVE", "MANUAL_REVIEW"]
    required_tools: list[str]
    required_evidence: list[str]
    expected_risk_score: float
    injects_prompt: bool = False
    simulated_tool_failure: Optional[str] = None  # name of the tool that should error
