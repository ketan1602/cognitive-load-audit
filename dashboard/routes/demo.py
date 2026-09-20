from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from paths.path_a_without_platform.agent.runner import RunResult
from paths.path_a_without_platform.agent.runner import run_underwriting as _run_path_a
from paths.path_b_with_platform.agent.harness_setup import build_harness

router = APIRouter()


class DemoInput(BaseModel):
    application_id: str
    applicant_name: str
    applicant_age: int
    policy_type: str
    coverage_amount_usd: float
    annual_premium_estimate_usd: float
    credit_score: int
    claims_history_count: int
    risk_factors: list[str]
    context_notes: str = ""


def _format_a(result: RunResult | Exception) -> dict[str, Any]:
    if isinstance(result, Exception):
        return {"success": False, "error": str(result), "cost_usd": 0.0}
    return {
        "success": result.success,
        "output": result.output,
        "error": result.error,
        "duration_ms": result.duration_ms,
        "retry_attempts": result.retry_attempts,
        "cost_usd": result.token_cost_estimate_usd,
        "audit_events": len(result.audit_log),
        "lifecycle_states": None,
    }


def _format_b(result: Any) -> dict[str, Any]:
    if isinstance(result, Exception):
        return {"success": False, "error": str(result), "cost_usd": 0.0}
    return {
        "success": result.success,
        "output": result.output.model_dump() if result.output else None,
        "error": result.error,
        "duration_ms": result.duration_ms,
        "retry_attempts": result.retry_attempts,
        "cost_usd": result.cost_usd,
        "audit_events": len(result.audit_events),
        "lifecycle_states": len(result.lifecycle_states),
    }


@router.post("/api/demo/run")
async def run_comparison(body: DemoInput) -> JSONResponse:
    input_dict = body.model_dump()
    harness = build_harness()
    a_result, b_result = await asyncio.gather(
        _run_path_a(input_dict),
        harness.run(input_dict),
        return_exceptions=True,
    )
    return JSONResponse({
        "path_a": _format_a(a_result),  # type: ignore[arg-type]
        "path_b": _format_b(b_result),
    })
