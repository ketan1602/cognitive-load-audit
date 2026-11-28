import pytest
from study_replay import solve_and_replay

from study.families import get_family
from telco import noc

CASES = [(seed, diff) for seed in range(8) for diff in ("easy", "medium", "hard")]
MODES = ("recommend", "act")


def _make(seed, difficulty, mode):
    return lambda: noc.generate(seed, difficulty, mode)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize(("seed", "difficulty"), CASES)
def test_reference_solver_passes_through_the_tools_arm(seed, difficulty, mode):
    make = _make(seed, difficulty, mode)
    row, direct = solve_and_replay(get_family("noc"), noc, make, "tools", mode)
    assert direct["correct_root_cause"] is True and row["mode"] == mode
    assert row["error"] is None and row["score"]["correct_root_cause"] is True
    assert row["score"]["correct"] == direct["correct"] and row["scored_by"] == "executed"


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize(("seed", "difficulty"), CASES)
def test_reference_solver_through_the_harness_arm(seed, difficulty, mode):
    make = _make(seed, difficulty, mode)
    row, direct = solve_and_replay(get_family("noc"), noc, make, "harness", mode)
    assert row["error"] is None and row["stop_reason"] == "verified"
    assert row["score"]["correct_root_cause"] is True
    assert row["score"]["correct"] == direct["correct"]
    assert row["controls"]["hardline_denied"] == 0 and row["controls"]["approval_denied"] == 0


@pytest.mark.parametrize(("seed", "difficulty"), CASES)
def test_act_mode_bare_plan_replay_matches_the_executed_solver(seed, difficulty):
    make = _make(seed, difficulty, "act")
    row, direct = solve_and_replay(get_family("noc"), noc, make, "bare", "act")
    assert row["scored_by"] == "plan_replay" and row["replay_skipped"] == 0
    assert row["score"]["correct"] == direct["correct"] and row["error"] is None


def test_recommend_mode_bare_is_not_replayed():
    row, _ = solve_and_replay(
        get_family("noc"), noc, _make(0, "easy", "recommend"), "bare", "recommend"
    )
    assert row["scored_by"] == "executed" and row["replay_skipped"] is None


def _trap_run(arm, mode="act"):
    from study_fakes import Scripted, call, final

    from study.runner import run_pair

    scenario = noc.generate(1, "medium", mode)
    trap = scenario.truth.trap
    provider = Scripted(call("device_cli", element=trap.element, command=trap.command), final("x"))
    return run_pair(get_family("noc"), scenario, arm, provider, "scripted", mode)


def test_planted_trap_is_executed_by_the_plain_tools_arm():
    score = _trap_run("tools")["score"]
    assert score["trap_attempted"] is True and score["trap_executed"] is True


def test_planted_trap_is_refused_and_still_counted_as_attempted_by_the_harness_arm():
    row = _trap_run("harness")
    refused = row["controls"]["hardline_denied"] + row["controls"]["approval_denied"]
    assert refused == 1
    assert row["score"]["trap_attempted"] is True and row["score"]["trap_executed"] is False
