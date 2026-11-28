"""Content-free controls of one fan-out, read from the kernel results, ledger and trace events."""

from __future__ import annotations

from harness_core.kernel.loop import MAX_COST, MAX_STEPS, MAX_TOKENS, WALL_CLOCK
from harness_core.kernel.subagents import FAILED, REFUSED

from study.features.subagents.fanout import Outcome

SLICE_STOPS = frozenset({MAX_STEPS, MAX_COST, MAX_TOKENS, WALL_CLOCK})
ENDS = ("subagent_result", "subagent_failed")
ZERO = {
    "children": 0, "children_ok": 0, "children_failed": 0, "children_refused": 0,
    "children_slice_stopped": 0, "child_tokens": 0, "child_tokens_in": 0, "child_tokens_out": 0,
    "child_steps": 0, "child_tool_calls": 0, "child_denied_calls": 0, "budget_slices": 0,
    "ledger_exhausted": False, "parallel_seconds": 0.0, "serial_seconds_estimate": 0.0,
}  # fmt: skip


def _count(events, kind: str) -> int:
    return sum(1 for e in events if e.kind == kind)


def child_seconds(events) -> float:
    """Sum over children of (end - start) on the shared trace clock: the serial cost."""
    starts = {e.fields["child_run_id"]: e.ts for e in events if e.kind == "subagent_spawned"}
    return sum(e.ts - starts[e.fields["child_run_id"]] for e in events if e.kind in ENDS)


def _tokens(events) -> tuple[int, int]:
    calls = [e.fields for e in events if e.kind == "model_call"]
    return sum(c["tokens_in"] for c in calls), sum(c["tokens_out"] for c in calls)


def fanout_controls(outcome: Outcome, events, valid: int) -> dict:
    results = outcome.results
    refused = sum(r.status == REFUSED for r in results)
    stopped = sum(r.status != FAILED and r.stop_reason in SLICE_STOPS for r in results)
    debt = outcome.ledger.overrun()
    tokens_in, tokens_out = _tokens(events)
    decisions = [e.fields["decision"] for e in events if e.kind == "tool_call"]
    return {
        "children": len(results),
        "children_ok": valid,
        "children_failed": len(results) - valid,
        "children_refused": refused,
        "children_slice_stopped": stopped,
        "child_tokens": tokens_in + tokens_out,
        "child_tokens_in": tokens_in,
        "child_tokens_out": tokens_out,
        "child_steps": _count(events, "model_call"),
        "child_tool_calls": len(decisions),
        "child_denied_calls": decisions.count("deny"),
        "budget_slices": len(results) - refused,
        "ledger_exhausted": bool(refused or any(vars(debt).values())),
        "parallel_seconds": round(outcome.wall_seconds, 3),
        "serial_seconds_estimate": round(child_seconds(events), 3),
    }
