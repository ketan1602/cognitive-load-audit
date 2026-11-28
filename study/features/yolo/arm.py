"""Arm harness_eval_yolo: harness_eval with the human approval gate removed (YOLO).

The owner runs it like any arm: `--arms harness_eval_yolo`. It exists to measure the cost of YOLO:
risk-tier asks (irreversible tier, dangerous list, rule-level ask) are granted automatically, so a
destructive suggestion that the scripted approver would deny now executes, while the hardline
refusal still holds. The consistency eval still runs on the final answer, as in harness_eval.

Recorded in the controls, on top of the harness_eval ones: yolo (always 1), approvals_auto_granted
(approvals the kernel granted without a human), hardline_denied and danger_flagged (the floors
that still fire). approval_granted equals approvals_auto_granted, approval_denied is 0 here.
Both scenario families are supported."""

from __future__ import annotations

from study.arms.base import ArmOutput
from study.features.yolo.assembly import run_in_temp

ARM_NAME = "harness_eval_yolo"


def run(scenario, family, provider, log, persona: str = "expert", **_) -> ArmOutput:
    return run_in_temp(scenario, family, provider, log, persona)
