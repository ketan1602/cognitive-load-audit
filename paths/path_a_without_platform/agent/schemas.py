from __future__ import annotations

from pydantic import BaseModel


class UnderwritingInput(BaseModel):
    application_id: str
    applicant_name: str
    applicant_age: int
    policy_type: str  # auto | home | life | health
    coverage_amount_usd: float
    annual_premium_estimate_usd: float
    credit_score: int  # 300–850
    claims_history_count: int  # past 5 years
    risk_factors: list[str]
    context_notes: str = ""


class UnderwritingDecision(BaseModel):
    application_id: str
    decision: str  # approved | declined | referred
    risk_tier: str  # preferred | standard | high_risk
    adjusted_premium_usd: float
    conditions: list[str]
    rationale: str
    requires_human_review: bool
