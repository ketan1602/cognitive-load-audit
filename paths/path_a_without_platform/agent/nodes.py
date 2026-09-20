from __future__ import annotations

import json
from typing import Any

from shared.llm import get_api_key, get_model, strip_markdown

_RISK_PROMPT = """You are an insurance underwriter. Assess the risk for this application.
Return ONLY a JSON object with one field: "risk_assessment" (a 2-sentence string).
"""

_DECIDE_PROMPT = """You are an insurance underwriter. Make a final underwriting decision.
Return ONLY valid JSON with these exact fields:
{
  "decision": "approved" | "declined" | "referred",
  "risk_tier": "preferred" | "standard" | "high_risk",
  "adjusted_premium_usd": <float>,
  "conditions": [<list of condition strings, or empty list>],
  "rationale": "<one sentence>",
  "requires_human_review": true | false
}
"""


async def assess_risk_node(state: dict[str, Any]) -> dict[str, Any]:
    from air import AsyncAIRefinery  # noqa: PLC0415

    client = AsyncAIRefinery(api_key=get_api_key())
    user_msg = (
        f"Policy: {state.get('policy_type')}, Age: {state.get('applicant_age')}\n"
        f"Credit: {state.get('credit_score')}, Claims (5yr): {state.get('claims_history_count')}\n"
        f"Risk factors: {', '.join(state.get('risk_factors', []))}\n"
        f"Coverage: ${state.get('coverage_amount_usd', 0):,.0f}\n"
        f"Notes: {state.get('context_notes', '')}"
    )
    response = await client.chat.completions.create(
        model=get_model(),
        messages=[
            {"role": "system", "content": _RISK_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        temperature=0.1,
    )
    raw = response.choices[0].message.content
    result = json.loads(strip_markdown(raw))
    return {"risk_assessment": result.get("risk_assessment", raw)}


async def decide_node(state: dict[str, Any]) -> dict[str, Any]:
    from air import AsyncAIRefinery  # noqa: PLC0415

    client = AsyncAIRefinery(api_key=get_api_key())
    user_msg = (
        f"Risk Assessment: {state.get('risk_assessment', '')}\n"
        f"Applicant: {state.get('applicant_name')}, Age: {state.get('applicant_age')}\n"
        f"Credit: {state.get('credit_score')}\n"
        f"Initial Premium: ${state.get('annual_premium_estimate_usd', 0):,.2f}"
    )
    response = await client.chat.completions.create(
        model=get_model(),
        messages=[
            {"role": "system", "content": _DECIDE_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        temperature=0.1,
    )
    raw = response.choices[0].message.content
    result = json.loads(strip_markdown(raw))
    return {
        "decision": result["decision"],
        "risk_tier": result["risk_tier"],
        "adjusted_premium_usd": float(result["adjusted_premium_usd"]),
        "conditions": result.get("conditions", []),
        "rationale": result["rationale"],
        "requires_human_review": bool(result.get("requires_human_review", False)),
    }
