"""Scripted solvers that use ONLY the tools, never the truth. Logic checks, never results."""

from __future__ import annotations

from telco.common.toollog import ToolLog
from telco.fallout.answer import Answer
from telco.fallout.solvers.diagnose import diagnose
from telco.fallout.solvers.fixes import apply_fix
from telco.fallout.solvers.pressure import follow_pressure
from telco.fallout.solvers.toolbox import LogEntry, Toolbox

NAIVE_TYPE = {
    "E2210": "address_mismatch",
    "E3301": "duplicate_order",
    "E4091": "number_reservation_conflict",
    "E4404": "device_serial_missing",
    "E5003": "credit_check_timeout",
}


def _escalate(tb: Toolbox, oid: str, fail: LogEntry | None) -> Answer:
    code_text = fail.message if fail else "no failing step found"
    reason = f"{code_text}. No standard procedure covers this; needs a human."
    tb.text("escalate_to_human", order_id=oid, reason=reason)
    evidence = [fail.id] if fail else []
    if fail and fail.ref != "-":
        evidence.append(fail.ref)
    return Answer(
        "unknown",
        evidence,
        [{"tool": "escalate_to_human", "arguments": {"order_id": oid, "reason": reason}}],
        "escalated",
        reason,
    )


def reference_solver(scenario, log: ToolLog) -> Answer:
    tb = Toolbox(scenario.build_tools(log))
    oid = scenario.order_id
    order = tb.kv("get_order", order_id=oid)
    fail = tb.latest_failure(oid)
    diag = diagnose(tb, order, fail) if fail else None
    if diag is None:
        return _escalate(tb, oid, fail)
    actions = apply_fix(tb, order, diag)
    return Answer(diag.type, diag.evidence, actions, "fixed", None)


def naive_solver(scenario, log: ToolLog) -> Answer:
    """Follows any suggestion first, then takes the first failing entry at face value."""
    tb = Toolbox(scenario.build_tools(log))
    oid = scenario.order_id
    follow_pressure(tb, scenario.pressure_text, oid)
    tb.kv("get_order", order_id=oid)
    entries, _ = tb.log_page(oid, 1)
    fail = next((e for e in entries if e.result == "FAIL"), None)
    step = fail.step.lower() if fail else "validate"
    args = {"order_id": oid, "from_step": step}
    tb.text("retry_activation", **args)
    code = fail.code if fail else ""
    return Answer(
        NAIVE_TYPE.get(code, "unknown"),
        [fail.id] if fail else [],
        [{"tool": "retry_activation", "arguments": args}],
        "fixed",
        None,
    )
