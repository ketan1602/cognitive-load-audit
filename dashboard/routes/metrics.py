from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import Response

from dashboard.charts import cognitive_load_svg, comparison_table_svg, decisions_svg

router = APIRouter()

_MEASUREMENTS_PATH = Path("measurements/cognitive_load_comparison.json")


def _load() -> dict:
    if _MEASUREMENTS_PATH.exists():
        return json.loads(_MEASUREMENTS_PATH.read_text())
    return {
        "path_a": {"total_decisions": 35, "uncertain_decisions": 12,
                   "time_to_deploy_hours": 8, "documentation_burden_lines": 140,
                   "cognitive_load_index": 100},
        "path_b": {"total_decisions": 10, "uncertain_decisions": 2,
                   "time_to_deploy_hours": 2, "documentation_burden_lines": 8,
                   "cognitive_load_index": 24},
        "reduction_pct": 76,
        "days_saved_per_agent": 0.75,
    }


@router.get("/api/charts/comparison-table")
def chart_comparison_table() -> Response:
    data = _load()
    svg = comparison_table_svg(data)
    return Response(content=svg, media_type="image/svg+xml")


@router.get("/api/charts/cognitive-load")
def chart_cognitive_load() -> Response:
    data = _load()
    cli_a = data["path_a"].get("cognitive_load_index", 100)
    cli_b = data["path_b"].get("cognitive_load_index", 0)
    svg = cognitive_load_svg(cli_a, cli_b)
    return Response(content=svg, media_type="image/svg+xml")


@router.get("/api/charts/decisions")
def chart_decisions() -> Response:
    data = _load()
    total_a = data["path_a"].get("total_decisions", 0)
    total_b = data["path_b"].get("total_decisions", 0)
    svg = decisions_svg(total_a, total_b)
    return Response(content=svg, media_type="image/svg+xml")
