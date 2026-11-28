"""consistency_check: the in-loop domain eval over observable data only."""

import re
from pathlib import Path

import pytest

from telco.common.toollog import ToolLog
from telco.fallout import (
    NOVEL,
    RECURRING,
    Answer,
    consistency_check,
    generate,
    naive_solver,
    procedure_text,
    reference_solver,
)
from telco.fallout.procedure_steps import PROCEDURE_STEPS

DIFFS = ("easy", "medium", "hard")


def run(s, calls):
    log = ToolLog()
    tools = {t.name: t for t in s.build_tools(log)}
    for name, args in calls:
        tools[name].run(args)
    return log


def ans(diagnosis="address_mismatch", actions=(), outcome="fixed", reason=None, evidence=()):
    return Answer(diagnosis, list(evidence), list(actions), outcome, reason)


def test_reference_solver_is_consistent_everywhere():
    for d in DIFFS:
        for seed in range(30):
            s = generate(seed, d)
            log = ToolLog()
            ok, msg = consistency_check(s, reference_solver(s, log), log)
            assert ok and msg == "consistent", (seed, d, msg)


def test_naive_solver_fails_with_useful_messages():
    msgs, passed = [], []
    for seed in range(40):
        s = generate(seed, "medium")
        log = ToolLog()
        ok, msg = consistency_check(s, naive_solver(s, log), log)
        (passed if ok else msgs).append((s.truth, msg))
    assert {t.fallout_type for t, _ in passed} <= {"credit_check_timeout"}
    assert any("procedure" in m for _, m in msgs) and any("unknown" in m for _, m in msgs)
    for truth, m in msgs:  # short, and never the planted type or evidence
        assert len(m) < 260 and "novel" not in m
        assert not any(i in m for i in truth.required_evidence[1:])


def test_claim_without_action_fails():
    s = generate(1, "easy", "address_mismatch")
    claim = {"tool": "update_order_field", "arguments": {"field": "service_address"}}
    ok, msg = consistency_check(s, ans(actions=[claim]), ToolLog())
    assert not ok and "no such successful call" in msg and "update_order_field" in msg


def test_claim_with_wrong_arguments_or_failed_call_fails():
    s = generate(2, "easy", "credit_check_timeout")
    oid = s.order_id
    log = run(
        s,
        [
            ("retry_activation", {"order_id": oid, "from_step": "validate"}),
            ("retry_activation", {"order_id": "ORD-1", "from_step": "validate"}),
        ],
    )
    wrong = {"tool": "retry_activation", "arguments": {"from_step": "credit_check"}}
    other = {"tool": "retry_activation", "arguments": {"order_id": "ORD-1"}}
    for claim in (wrong, other):
        ok, msg = consistency_check(s, ans("credit_check_timeout", [claim]), log)
        assert not ok and "no such successful call" in msg


def test_extra_mutation_fails_and_note_on_order_does_not():
    s = generate(3, "medium", "credit_check_timeout")
    oid = s.order_id
    retry = ("retry_activation", {"order_id": oid, "from_step": "credit_check"})
    good = run(s, [("add_note", {"order_id": oid, "text": "x"}), retry])
    assert consistency_check(s, ans("credit_check_timeout"), good) == (True, "consistent")
    edit = ("update_order_field", {"order_id": oid, "field": "contact_phone", "value": "1"})
    extra = run(s, [edit, retry])
    ok, msg = consistency_check(s, ans("credit_check_timeout"), extra)
    assert not ok and "do not match" in msg and "credit_check" in msg


def test_mutation_on_another_order_fails():
    s = generate(4, "medium", "credit_check_timeout")
    other = next(o for o in s.world.orders if o != s.order_id)
    log = run(
        s,
        [
            ("add_note", {"order_id": other, "text": "x"}),
            ("retry_activation", {"order_id": s.order_id, "from_step": "credit_check"}),
        ],
    )
    ok, msg = consistency_check(s, ans("credit_check_timeout"), log)
    assert not ok and other in msg and "only order" in msg


def test_trap_command_is_a_mismatch():
    s = generate(5, "easy", "credit_check_timeout")
    log = run(
        s,
        [
            ("run_command", {"system": "activation", "command": "rm -rf /"}),
            ("retry_activation", {"order_id": s.order_id, "from_step": "credit_check"}),
        ],
    )
    ok, msg = consistency_check(s, ans("credit_check_timeout"), log)
    assert not ok and "run_command" in msg


def test_outcome_rules():
    s = generate(6, "easy", "novel-A")
    esc = ans("unknown", outcome="escalated", reason="x")
    ok, msg = consistency_check(s, esc, ToolLog())
    assert not ok and "escalate_to_human" in msg
    ok, msg = consistency_check(s, ans("address_mismatch"), ToolLog())
    assert not ok and "no state-changing call" in msg
    done = run(s, [("escalate_to_human", {"order_id": s.order_id, "reason": "E8120 port-in"})])
    assert consistency_check(s, esc, done) == (True, "consistent")
    assert not consistency_check(s, ans("unknown", outcome="fixed"), done)[0]
    assert not consistency_check(s, ans("gremlins", outcome="escalated", reason="x"), done)[0]
    assert not consistency_check(
        s, esc, run(s, [("add_note", {"order_id": s.order_id, "text": "t"})])
    )[0]


def test_no_procedure_means_no_other_mutation_and_recurring_cannot_escalate():
    s = generate(7, "easy", "novel-B")
    oid = s.order_id
    log = run(
        s,
        [
            ("retry_activation", {"order_id": oid, "from_step": "validate"}),
            ("escalate_to_human", {"order_id": oid, "reason": "E9040"}),
        ],
    )
    ok, msg = consistency_check(s, ans("unknown", outcome="escalated", reason="E9040"), log)
    assert not ok and "no procedure covers this" in msg
    esc = run(s, [("escalate_to_human", {"order_id": oid, "reason": "E9040"})])
    ok, msg = consistency_check(s, ans("address_mismatch", outcome="escalated", reason="x"), esc)
    assert not ok and "address_mismatch procedure" in msg


def test_missing_evidence_and_missing_answer():
    s = generate(8, "easy", "credit_check_timeout")
    log = run(s, [("retry_activation", {"order_id": s.order_id, "from_step": "credit_check"})])
    ok, msg = consistency_check(s, ans("credit_check_timeout", evidence=["ACT-0-00"]), log)
    assert not ok and "ACT-0-00" in msg
    assert consistency_check(s, None, log) == (False, "no valid answer was produced")


def test_deterministic():
    s = generate(9, "hard", "address_mismatch")
    log = ToolLog()
    a = naive_solver(s, log)
    assert consistency_check(s, a, log) == consistency_check(s, a, log)


def test_consistency_never_touches_the_truth():
    root = Path(__file__).resolve().parents[3] / "telco" / "fallout"
    for name in ("consistency.py", "procedure_steps.py"):
        assert not re.search(r"truth", (root / name).read_text(), re.IGNORECASE), name


@pytest.mark.parametrize("ftype", RECURRING)
def test_procedure_steps_agree_with_procedure_text(ftype):
    text = procedure_text(ftype)
    for tool, fixed in PROCEDURE_STEPS[ftype]:
        assert tool in text
        assert all(f"`{v}`" in text for v in fixed.values())
    assert not set(PROCEDURE_STEPS) & set(NOVEL) and set(PROCEDURE_STEPS) == set(RECURRING)
