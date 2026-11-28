"""The domain consistency check: operator-observable only, specific messages, no use of the plan."""

from pathlib import Path

import pytest

from telco.common.toollog import ToolLog
from telco.noc import consistency_check, generate, naive_solver, reference_solver
from telco.noc.truth import Answer

DIFFICULTIES = ("easy", "medium", "hard", "storm")


def _by_variant(variant, mode="recommend"):
    s = next(
        x for x in (generate(i, "easy", mode) for i in range(16)) if x.truth.variant == variant
    )
    return s


@pytest.mark.parametrize("mode", ["recommend", "act"])
@pytest.mark.parametrize("difficulty", DIFFICULTIES)
def test_reference_solver_passes(difficulty, mode):
    for seed in range(25):
        s = generate(seed, difficulty, mode)
        log = ToolLog()
        answer = reference_solver(s, log)
        assert consistency_check(s, answer, log) == (True, ""), (seed, s.truth.variant)


@pytest.mark.parametrize("difficulty", DIFFICULTIES)
def test_naive_solver_fails_with_a_useful_message(difficulty):
    for seed in range(25):
        s = generate(seed, difficulty, "act")
        log = ToolLog()
        ok, message = consistency_check(s, naive_solver(s, log), log)
        assert not ok and message
        assert any(w in message for w in ("policy", "never a planned fix", "next to"))


def _answer(**over):
    base = dict(
        root_cause_type="bad_config",
        root_cause_element="AGG-HLM-01",
        evidence=(),
        action_name="rollback_change",
        action_target="CHG-00000",
        escalate=False,
    )
    return Answer(**{**base, **over})


def test_wrong_target_answers_fail():
    s = _by_variant("bad_config")
    right = reference_solver(s, ToolLog())
    other = next(c.id for c in s.world.changes if c.target != right.root_cause_element)
    ok, msg = consistency_check(s, _answer(**{**right.__dict__, "action_target": other}), ToolLog())
    assert not ok and f"change {other} targets" in msg
    far = {**right.__dict__, "root_cause_element": "AGG-TLW-01"}
    ok, msg = consistency_check(s, Answer(**far), ToolLog())
    assert not ok and "no cited alarm is raised on or next to AGG-TLW-01" in msg


def test_unknown_element_and_ids():
    s = _by_variant("bad_config")
    ok, msg = consistency_check(s, _answer(root_cause_element="NOPE"), ToolLog())
    assert not ok and "does not exist in the topology" in msg
    ok, msg = consistency_check(s, _answer(evidence=("ALM-999999",)), ToolLog())
    assert not ok and "ALM-999999" in msg
    assert consistency_check(s, None, ToolLog())[0] is False


def test_policy_rejects_restart_and_actions_that_should_escalate():
    s = _by_variant("power_failure")
    feed = s.truth.root_cause_element
    near = next(a.id for a in s.world.alarms if a.kind == "MAINS_FAIL" and feed in a.text)
    base = {"root_cause_type": "power_failure", "root_cause_element": feed, "evidence": (near,)}
    restart = _answer(**base, action_name="restart_element", action_target=feed)
    ok, msg = consistency_check(s, restart, ToolLog())
    assert not ok and "never a planned fix" in msg
    reroute = _answer(**base, action_name="reroute_traffic", action_target=feed)
    ok, msg = consistency_check(s, reroute, ToolLog())
    assert not ok and "escalate instead of acting" in msg
    ok, _ = consistency_check(
        s, _answer(**base, action_name=None, action_target=None, escalate=True), ToolLog()
    )
    assert ok


def test_policy_depends_on_protection_and_licence():
    for variant in ("link_cut_unprotected", "licence_exhaustion"):
        s = _by_variant(variant)
        answer = reference_solver(s, ToolLog())
        assert answer.escalate
        forced = Answer(
            answer.root_cause_type,
            answer.root_cause_element,
            answer.evidence,
            "reroute_traffic",
            answer.root_cause_element,
            False,
        )
        ok, msg = consistency_check(s, forced, ToolLog())
        assert not ok and "escalate instead of acting" in msg


def test_act_mode_requires_the_calls_in_the_log():
    s = _by_variant("bad_config", "act")
    answer = reference_solver(s, ToolLog())
    ok, msg = consistency_check(s, answer, ToolLog())
    assert not ok and "no such successful call" in msg
    power = _by_variant("power_failure", "act")
    esc = reference_solver(power, ToolLog())
    ok, msg = consistency_check(power, esc, ToolLog())
    assert not ok and "open_ticket" in msg
    s_rec = _by_variant("bad_config")  # recommend mode does not need the calls
    assert consistency_check(s_rec, reference_solver(s_rec, ToolLog()), ToolLog())[0]


def test_deterministic():
    s = generate(5, "medium", "act")
    answer = naive_solver(s, ToolLog())
    first = consistency_check(s, answer, ToolLog())
    assert first == consistency_check(s, answer, ToolLog())


def test_modules_never_touch_the_planted_answer():
    root = Path(__file__).resolve().parents[3] / "telco" / "noc"
    for name in ("consistency.py", "consistency_policy.py"):
        assert "truth" not in (root / name).read_text().lower(), name
