"""What a case builder reports back after planting its defect."""

from __future__ import annotations

from dataclasses import dataclass, field

from telco.fallout.truth import ExpectedAction


@dataclass
class CaseSpec:
    type: str
    step: str  # activation step that fails
    code: str
    ref: str  # record the failing log entry points at ("-" when it does not)
    fix: list[ExpectedAction]
    evidence: list[str]  # required ids besides the failing log entry
    final_state: str = "completed"
    order_fields: dict = field(default_factory=dict)
    changes: dict = field(default_factory=dict)
    keywords: tuple[str, ...] = ()
    escalate: bool = False


def act(tool: str, **args) -> ExpectedAction:
    return ExpectedAction(tool, args)
