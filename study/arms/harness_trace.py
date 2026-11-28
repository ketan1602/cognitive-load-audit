"""Content-free control summary of one harness run, read from the kernel telemetry events."""

from __future__ import annotations

from collections import Counter

from harness_core.kernel.loop import VERIFY_EXHAUSTED

EXECUTED = ("allow", "approved")


def _count(events, kind: str) -> int:
    return sum(1 for e in events if e.kind == kind)


def _tool_decisions(events) -> Counter:
    return Counter(str(e.fields.get("decision")) for e in events if e.kind == "tool_call")


def summarize(telemetry, result, approver) -> dict:
    events = telemetry.events
    decisions = _tool_decisions(events)
    hardline = _count(events, "hardline_denied")
    failed = sum(1 for e in events if e.kind == "verify" and e.fields.get("exit_code") != 0)
    exhausted = result.stop_reason == VERIFY_EXHAUSTED
    return {
        "stop_reason": result.stop_reason,
        "status": result.status,
        "policy_denied": decisions["deny"] - hardline,
        "hardline_denied": hardline,
        "danger_flagged": _count(events, "danger_flagged"),
        "approval_requested": _count(events, "approval_requested"),
        "approval_granted": approver.granted,
        "approval_denied": approver.denied,
        "verify_attempts": result.verify_attempts,
        "verify_retries": failed - 1 if exhausted and failed else failed,
        "stuck_stops": _count(events, "stuck"),
        "trace_events": len(events),
        "approval_label": approver.label,
    }


def requested_calls(telemetry) -> int:
    """Tool calls the model asked for (an 'ask' stop is counted once, when it resumes)."""
    return sum(
        1 for e in telemetry.events if e.kind == "tool_call" and e.fields["decision"] != "ask"
    )
