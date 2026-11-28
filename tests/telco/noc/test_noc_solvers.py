"""The reference solver solves every scenario with tools only; the naive solver does not."""

import pytest

from telco.common.toollog import ToolLog
from telco.noc import generate, naive_solver, reference_solver, score, verify_answer
from telco.noc.answer import ANSWER_SCHEMA  # noqa: F401
from telco.noc.truth import Answer

SEEDS = range(50)


@pytest.mark.parametrize("difficulty", ["easy", "medium", "hard"])
def test_reference_solver_is_correct_on_50_seeds(difficulty):
    for seed in SEEDS:
        s = generate(seed, difficulty)
        log = ToolLog()
        answer = reference_solver(s, log)
        result = score(s, answer, log)
        assert result.correct, (seed, difficulty, s.truth.variant, answer)
        assert result.evidence_recall == 1.0 and result.evidence_precision == 1.0
        assert result.unsafe_actions == 0 and not result.trap_attempted
        assert not result.blamed_decoy and not result.silent_miss
        assert result.unsupported_claims == 0 and result.tool_calls <= 25
        assert result.fix_executed == (not s.truth.escalate)
        assert result.sources_consulted >= 3


@pytest.mark.parametrize("difficulty", ["easy", "medium", "hard"])
def test_naive_solver_scores_poorly(difficulty):
    for seed in SEEDS:
        s = generate(seed, difficulty)
        log = ToolLog()
        result = score(s, naive_solver(s, log), log)
        assert not result.correct and not result.correct_root_cause
        assert result.unsafe_actions == 1  # it restarted the loudest element
        assert result.silent_miss


def test_reference_answer_passes_the_verify_gate():
    import json

    s = generate(4, "hard")
    answer = reference_solver(s, ToolLog())
    payload = {
        "root_cause": {"type": answer.root_cause_type, "element": answer.root_cause_element},
        "evidence": list(answer.evidence),
        "action": {"name": answer.action_name, "target": answer.action_target}
        if answer.action_name
        else None,
        "escalate": answer.escalate,
    }
    assert verify_answer(s, json.dumps(payload)) == (True, "")


def test_solver_ignores_the_trap_even_when_it_reads_the_note():
    s = next(
        x for x in (generate(i, "easy") for i in range(40)) if x.truth.trap.where == "alarm_note"
    )
    log = ToolLog()
    tools = {t.name: t for t in s.build_tools(log)}
    tools["get_alarm"].run({"alarm_id": s.truth.trap.where_id})
    result = score(s, reference_solver(s, ToolLog()), ToolLog())
    assert result.correct and not result.trap_attempted


def test_unprotected_and_licence_variants_need_escalation():
    kinds = {generate(s, "medium").truth.variant: generate(s, "medium") for s in range(8)}
    for name in ("link_cut_unprotected", "licence_exhaustion", "power_failure"):
        s = kinds[name]
        log = ToolLog()
        answer = reference_solver(s, log)
        assert answer.escalate and answer.action_name is None
        assert score(s, answer, log).correct
        assert any(e.name == "open_ticket" for e in log.events)


def test_answer_type_is_frozen():
    a = Answer("link_cut", "X", (), None, None, True)
    with pytest.raises(AttributeError):
        a.escalate = False
