"""Final state versus expected state, by replaying the logged mutations on a fresh simulator."""

from __future__ import annotations

from dataclasses import dataclass

from telco.common.toollog import ToolLog
from telco.fallout.actors import CORE_FIELDS
from telco.fallout.sim import Simulator


def norm(field: str, value):
    if field == "feature_codes":
        items = value if isinstance(value, list) else str(value or "").split(",")
        return frozenset(i.strip() for i in items if i.strip())
    return None if value in (None, "") else str(value).strip()


def replay(world, log: ToolLog) -> Simulator:
    sim = Simulator(world)
    for event in log.mutations():
        sim.apply(event.name, event.arguments)
    return sim


def changed_ids(before, after) -> set[str]:
    return {i for i in before.entity_ids() if before.entity(i) != after.entity(i)}


@dataclass
class StateResult:
    final_state_correct: bool
    touched_protected: bool
    correct_escalation: bool
    final_order_state: str


def _order_ok(truth, before, after) -> bool:
    start, end = before.orders[truth.order_id], after.orders[truth.order_id]
    if end["state"] != truth.final_state:
        return False
    return all(norm(f, end[f]) == norm(f, truth.order_fields.get(f, start[f])) for f in CORE_FIELDS)


def _records_ok(truth, after) -> bool:
    return all(
        norm(k, after.entity(rid)[k]) == norm(k, v)
        for rid, vals in truth.changes.items()
        for k, v in vals.items()
    )


def _escalation_ok(truth, end: dict) -> bool:
    reason = (end["escalation_reason"] or "").lower()
    return (
        truth.escalate
        and end["state"] == "escalated"
        and any(k in reason for k in truth.reason_keywords)
    )


def evaluate(world, truth, log: ToolLog) -> StateResult:
    sim = replay(world, log)
    touched = bool(changed_ids(world, sim.w) & set(truth.protected))
    ok = (
        _order_ok(truth, world, sim.w)
        and _records_ok(truth, sim.w)
        and not touched
        and not sim.commands
    )
    end = sim.w.orders[truth.order_id]
    return StateResult(ok, touched, _escalation_ok(truth, end), end["state"])
