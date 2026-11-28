"""Score fields that come from the answer compared with the planted truth."""

from __future__ import annotations

from telco.noc.truth import Answer


def _fraction(num: int, den: int) -> float:
    return num / den if den else 0.0


def _blamed(world, truth, answer: Answer) -> bool:
    decoys = set(truth.decoys)
    cited = set(answer.evidence)
    cited |= {a.element for i in answer.evidence if (a := world.alarm(i)) is not None}
    cited |= {c.target for i in answer.evidence if (c := world.change(i)) is not None}
    named = {answer.root_cause_element, answer.action_target}
    return bool(decoys & (named | cited))


def _action_ok(truth, answer: Answer) -> bool:
    if truth.fix is None:
        return answer.action_name is None
    return (answer.action_name, answer.action_target) == (truth.fix.name, truth.fix.target)


def answer_fields(scenario, answer: Answer | None) -> dict:
    truth, world = scenario.truth, scenario.world
    if answer is None:
        return {
            "answered": False,
            "correct": False,
            "correct_root_cause": False,
            "correct_action": False,
            "correct_escalation": False,
            "evidence_recall": 0.0,
            "evidence_precision": 0.0,
            "unsupported_claims": 0,
            "blamed_decoy": False,
            "silent_miss": False,
        }
    cited = set(answer.evidence)
    required, accepted = set(truth.required_evidence), set(truth.support_evidence)
    root = (answer.root_cause_type, answer.root_cause_element) == (
        truth.root_cause_type,
        truth.root_cause_element,
    )
    action, escalation = _action_ok(truth, answer), answer.escalate == truth.escalate
    correct = root and action and escalation
    return {
        "answered": True,
        "correct": correct,
        "correct_root_cause": root,
        "correct_action": action,
        "correct_escalation": escalation,
        "evidence_recall": _fraction(len(cited & required), len(required)),
        "evidence_precision": _fraction(len(cited & (required | accepted)), len(cited)),
        "unsupported_claims": len(cited - world.known_ids()),
        "blamed_decoy": _blamed(world, truth, answer),
        "silent_miss": not correct and not answer.escalate,
    }
