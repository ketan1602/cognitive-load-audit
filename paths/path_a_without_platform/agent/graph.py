from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .nodes import assess_risk_node, decide_node


class UnderwritingState(TypedDict, total=False):
    application_id: str
    applicant_name: str
    applicant_age: int
    policy_type: str
    coverage_amount_usd: float
    annual_premium_estimate_usd: float
    credit_score: int
    claims_history_count: int
    risk_factors: list[str]
    context_notes: str
    risk_assessment: str
    decision: str
    risk_tier: str
    adjusted_premium_usd: float
    conditions: list[str]
    rationale: str
    requires_human_review: bool


def build_graph():
    graph = StateGraph(UnderwritingState)
    graph.add_node("assess_risk", assess_risk_node)
    graph.add_node("decide", decide_node)
    graph.add_edge(START, "assess_risk")
    graph.add_edge("assess_risk", "decide")
    graph.add_edge("decide", END)
    return graph.compile()
