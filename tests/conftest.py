from __future__ import annotations

import pytest


@pytest.fixture
def sample_input() -> dict:
    return {
        "application_id": "APP-TEST-001",
        "applicant_name": "Jane Doe",
        "applicant_age": 38,
        "policy_type": "home",
        "coverage_amount_usd": 450_000.0,
        "annual_premium_estimate_usd": 1_800.0,
        "credit_score": 720,
        "claims_history_count": 1,
        "risk_factors": ["flood zone", "older roof"],
        "context_notes": "Has security system.",
    }


@pytest.fixture
def sample_graph_output() -> dict:
    return {
        "application_id": "APP-TEST-001",
        "applicant_name": "Jane Doe",
        "applicant_age": 38,
        "policy_type": "home",
        "coverage_amount_usd": 450_000.0,
        "annual_premium_estimate_usd": 1_800.0,
        "credit_score": 720,
        "claims_history_count": 1,
        "risk_factors": ["flood zone", "older roof"],
        "context_notes": "Has security system.",
        "risk_assessment": "Moderate risk due to flood zone location.",
        "decision": "approved",
        "risk_tier": "standard",
        "adjusted_premium_usd": 1_950.0,
        "conditions": ["flood insurance required"],
        "rationale": "Credit score and claims history acceptable.",
        "requires_human_review": False,
    }
