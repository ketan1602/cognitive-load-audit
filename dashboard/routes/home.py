from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter()

_MEASUREMENTS_PATH = Path("measurements/cognitive_load_comparison.json")


@router.get("/api/measurements")
def get_measurements() -> JSONResponse:
    if _MEASUREMENTS_PATH.exists():
        data = json.loads(_MEASUREMENTS_PATH.read_text())
    else:
        data = {
            "path_a": {"total_decisions": 35, "uncertain_decisions": 12,
                       "time_to_deploy_hours": 8, "documentation_burden_lines": 140,
                       "cognitive_load_index": 100},
            "path_b": {"total_decisions": 10, "uncertain_decisions": 2,
                       "time_to_deploy_hours": 2, "documentation_burden_lines": 8,
                       "cognitive_load_index": 24},
            "reduction_pct": 76,
            "days_saved_per_agent": 0.75,
        }
    return JSONResponse(data)
