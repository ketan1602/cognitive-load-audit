"""Arm harness_eval_subagents (NOC only): the harness_eval assembly plus concurrent read-only
investigator subagents the parent can fan out to.

The parent is exactly the harness_eval arm: same policy, floors, scripted approver, operator block,
and the same verify plus consistency gate on its final answer. The addition is one READ tool,
`delegate_investigation` (see delegate.py). Writes are made only by the parent, through approvals.

Recorded in the controls: children, children_ok, children_failed, children_refused,
children_slice_stopped, child_tokens (and _in/_out), child_steps, child_tool_calls,
child_denied_calls, budget_slices, ledger_exhausted, parallel_seconds (wall of the fan-out) and
serial_seconds_estimate (sum of the children's own seconds). A run that never delegates records
children = 0. The heavy imports are inside run(): this module is imported while `study.arms` is
still initialising, so it must not import from it at load time."""

from __future__ import annotations

ARM_NAME = "harness_eval_subagents"
SUPPORTED = ("noc",)


class UnsupportedFamily(ValueError):
    """Recorded by the runner as the row's error, under this exact name."""


UnsupportedFamily.__name__ = "unsupported_family"


def run(scenario, family, provider, log, persona: str = "expert", **_):
    if family.name not in SUPPORTED:
        raise UnsupportedFamily(f"{ARM_NAME} supports {list(SUPPORTED)}, not '{family.name}'")
    from study.features.subagents.assembly import run_noc

    return run_noc(scenario, family, provider, log, persona)
