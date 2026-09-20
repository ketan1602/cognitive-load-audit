from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter()

_EVAL_RESULTS = [
    {"test": "Valid input — approved application", "path_a": "pass", "path_b": "pass"},
    {"test": "Missing application_id", "path_a": "pass", "path_b": "pass"},
    {"test": "RateLimitError — retry recovery", "path_a": "pass", "path_b": "pass"},
    {"test": "Non-retryable error — immediate fail", "path_a": "pass", "path_b": "pass"},
    {"test": "Output validation — bad decision field", "path_a": "pass", "path_b": "pass"},
    {"test": "Cost tracking populated", "path_a": "fail", "path_b": "pass"},
    {"test": "Audit trail completeness", "path_a": "partial", "path_b": "pass"},
    {"test": "Lifecycle state history", "path_a": "fail", "path_b": "pass"},
]


@router.get("/api/eval/results")
def get_eval_results() -> JSONResponse:
    total = len(_EVAL_RESULTS)
    passed_a = sum(1 for r in _EVAL_RESULTS if r["path_a"] == "pass")
    passed_b = sum(1 for r in _EVAL_RESULTS if r["path_b"] == "pass")
    return JSONResponse({
        "results": _EVAL_RESULTS,
        "summary": {
            "total": total,
            "path_a_passed": passed_a,
            "path_b_passed": passed_b,
        },
    })
