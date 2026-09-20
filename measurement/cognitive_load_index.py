from __future__ import annotations

import json
from pathlib import Path

_DECISION_WEIGHT = 3.0
_UNCERTAINTY_WEIGHT = 2.0
_DOC_BURDEN_DIVISOR = 10.0
_TIME_WEIGHT = 5.0


def _raw_cli(metrics: dict) -> float:
    """Compute raw Cognitive Load Index score from path metrics."""
    return (
        metrics["total_decisions"] * _DECISION_WEIGHT
        + metrics["uncertain_decisions"] * _UNCERTAINTY_WEIGHT
        + metrics["documentation_burden_lines"] / _DOC_BURDEN_DIVISOR
        + metrics["time_to_deploy_hours"] * _TIME_WEIGHT
    )


class CognitiveLoadIndex:
    """
    Calculates the Cognitive Load Index (CLI) for two build paths.

    Path A is treated as the baseline (CLI = 100). Path B's CLI is
    expressed as a percentage of Path A's raw score.
    """

    def calculate(self, path_a_metrics: dict, path_b_metrics: dict) -> dict:
        raw_a = _raw_cli(path_a_metrics)
        raw_b = _raw_cli(path_b_metrics)
        baseline = raw_a if raw_a > 0 else 1.0
        cli_a = 100.0
        cli_b = round((raw_b / baseline) * 100.0, 1)
        reduction_pct = round((1.0 - raw_b / baseline) * 100.0, 1)
        days_saved = round(
            (path_a_metrics["time_to_deploy_hours"] - path_b_metrics["time_to_deploy_hours"])
            / 8.0,
            1,
        )
        return {
            "path_a": {**path_a_metrics, "cognitive_load_index": cli_a},
            "path_b": {**path_b_metrics, "cognitive_load_index": cli_b},
            "reduction_pct": reduction_pct,
            "days_saved_per_agent": max(days_saved, 0.0),
        }

    def load_and_save(
        self,
        path_a_metrics: dict,
        path_b_metrics: dict,
        output_path: str = "measurements/cognitive_load_comparison.json",
    ) -> dict:
        result = self.calculate(path_a_metrics, path_b_metrics)
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2))
        return result
