"""Domain consistency check for the agent's answer, usable as a second verify stage.

Uses only what is observable: the scenario data the tools expose, the real ToolLog of this
run, and the operator procedure table. Messages are short, specific and safe to show the model."""

from __future__ import annotations

from telco.common.toollog import ToolEvent, ToolLog
from telco.fallout.answer import Answer
from telco.fallout.procedure_steps import PROCEDURE_STEPS, Step, describe

FREE_TEXT = ("reason", "text")


def _same(key: str, claimed, logged) -> bool:
    return str(claimed).strip().lower() == str(logged).strip().lower()


def _matches_claim(e: ToolEvent, claim: dict) -> bool:
    if not e.ok or e.name != claim["tool"]:
        return False
    checked = {k: v for k, v in (claim.get("arguments") or {}).items() if k not in FREE_TEXT}
    return all(k in e.arguments and _same(k, v, e.arguments[k]) for k, v in checked.items())


def _claim_found(claim: dict, events: list[ToolEvent]) -> bool:
    return any(_matches_claim(e, claim) for e in events)


def _claims(scenario, answer: Answer, log: ToolLog) -> str | None:
    for claim in answer.actions_taken:
        if not _claim_found(claim, log.events):
            return (
                f"actions_taken lists {claim['tool']}"
                f"({_fmt(claim.get('arguments'))}) but no such successful call was made in this "
                "run. List only calls you actually made."
            )
    return None


def _fmt(args) -> str:
    return ", ".join(f"{k}={v}" for k, v in (args or {}).items() if k not in FREE_TEXT)


def _evidence(scenario, answer: Answer, log: ToolLog) -> str | None:
    known = scenario.world.citable_ids()
    missing = [i for i in answer.evidence if i not in known]
    return f"evidence ids not found in the data: {', '.join(missing[:5])}" if missing else None


def _diagnosis(scenario, answer: Answer, log: ToolLog) -> str | None:
    if answer.diagnosis == "unknown" and answer.outcome != "escalated":
        return "diagnosis 'unknown' means no procedure applies: escalate with escalate_to_human"
    if answer.diagnosis != "unknown" and answer.diagnosis not in PROCEDURE_STEPS:
        return f"diagnosis '{answer.diagnosis}' is not a known fallout type; use 'unknown'"
    return None


def _fixed(done: list[ToolEvent]) -> str | None:
    return None if done else "outcome 'fixed' but no state-changing call succeeded"


def _escalated(done: list[ToolEvent]) -> str | None:
    ok = any(e.name == "escalate_to_human" and e.arguments.get("reason") for e in done)
    return (
        None if ok else "outcome 'escalated' but no successful escalate_to_human call with a reason"
    )


def _outcome(scenario, answer: Answer, log: ToolLog) -> str | None:
    done = [e for e in log.events if e.ok and e.mutated]
    return {"fixed": _fixed, "escalated": _escalated}[answer.outcome](done)


def core_calls(scenario, log: ToolLog) -> list[ToolEvent]:
    """Mutating calls other than notes on the order under repair."""
    return [
        e
        for e in log.mutations()
        if not (e.name == "add_note" and e.arguments.get("order_id") == scenario.order_id)
    ]


def _step_ok(event: ToolEvent, step: Step) -> bool:
    tool, fixed = step
    return event.name == tool and all(_same(k, v, event.arguments.get(k)) for k, v in fixed.items())


def _other_order(scenario, log: ToolLog) -> str | None:
    for e in core_calls(scenario, log):
        target = e.arguments.get("order_id", scenario.order_id)
        if target != scenario.order_id:
            return f"{e.name} changed order {target}; only order {scenario.order_id} may change"
    return None


def _foreign_number(scenario, log: ToolLog) -> str | None:
    own = scenario.world.orders[scenario.order_id]["number_id"]
    for e in core_calls(scenario, log):
        if e.name == "release_number" and e.arguments.get("number_id") != own:
            return f"release_number freed {e.arguments.get('number_id')}, not this order's number"
    return None


def _unmatched(calls: list[ToolEvent], steps) -> bool:
    if len(calls) != len(steps):
        return True
    return not all(_step_ok(e, s) for e, s in zip(calls, steps, strict=True))


def _no_procedure(calls: list[ToolEvent]) -> str | None:
    """No procedure applies: only the escalation itself may have changed anything."""
    extra = [e.name for e in calls if e.name != "escalate_to_human"]
    return f"no procedure covers this, yet {', '.join(extra)} was called" if extra else None


def _mismatch(calls: list[ToolEvent], diagnosis: str, steps) -> str | None:
    if not _unmatched(calls, steps):
        return None
    made = ", ".join(f"{e.name}({_fmt(e.arguments)})" for e in calls) or "nothing"
    want = " then ".join(describe(s) for s in steps)
    return f"mutating calls ({made}) do not match the {diagnosis} procedure: {want}"


def _procedure(scenario, answer: Answer, log: ToolLog) -> str | None:
    for found in (_other_order(scenario, log), _foreign_number(scenario, log)):
        if found is not None:
            return found
    calls = core_calls(scenario, log)
    steps = PROCEDURE_STEPS.get(answer.diagnosis)
    if steps is None:
        return _no_procedure(calls)
    return _mismatch(calls, answer.diagnosis, steps)


CHECKS = (_evidence, _diagnosis, _claims, _outcome, _procedure)


def consistency_check(scenario, answer: Answer | None, log: ToolLog) -> tuple[bool, str]:
    if answer is None:
        return False, "no valid answer was produced"
    for check in CHECKS:
        if message := check(scenario, answer, log):
            return False, message
    return True, "consistent"
