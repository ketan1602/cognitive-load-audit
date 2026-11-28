import json
from dataclasses import replace

import pytest
from study_fakes import GOOD, FakeScenario, Scripted, call, fake_family, final
from study_replay import solve_and_replay

from study import run
from study.arms import ARMS, CORE_ARMS, DEFAULT_ARMS
from study.arms.eval_kinds import check_kinds
from study.families import get_family
from study.paired import paired
from study.personas import PERSONAS
from study.runner import run_pair
from telco import fallout, noc
from telco.common.toollog import ToolLog

WRONG = json.dumps({"cause": "el-9", "evidence": ["a-1"]})  # well formed, names no real element
BAD = "not json"


def run_eval(*replies, persona="expert"):
    out = ARMS["harness_eval"](
        FakeScenario("s0", 0), fake_family(), Scripted(*replies), ToolLog(), persona=persona
    )
    return out


def test_arm_registry_and_defaults():
    assert list(ARMS)[:4] == ["bare", "tools", "harness", "harness_eval"]
    assert tuple(list(ARMS)[:4]) == CORE_ARMS
    assert DEFAULT_ARMS == ("bare", "tools", "harness")
    args = run.build_parser().parse_args(["--scenario", "noc", "--seeds", "1"])
    assert args.arms == DEFAULT_ARMS
    chosen = ["--arms", "bare,tools,harness,harness_eval"]
    args = run.build_parser().parse_args(["--scenario", "noc", "--seeds", "1", *chosen])
    assert run._check(args, get_family("noc")) == "act"


def test_wrong_target_first_then_right_after_the_eval_message():
    provider = Scripted(final(WRONG), final(GOOD))
    out = ARMS["harness_eval"](FakeScenario("s0", 0), fake_family(), provider, ToolLog())
    assert out.answer_text == GOOD and out.stop_reason == "verified"
    c = out.controls
    assert (c["eval_failures"], c["eval_retries"], c["eval_exhausted"]) == (1, 1, False)
    assert c["structure_failures"] == 0 and c["eval_kinds"] == {"unknown_reference": 1}
    feedback = [m["content"] for m in provider.seen[-1][0] if m["role"] == "user"][-1]
    assert "does not exist in the topology" in feedback and "<verify_output>" in feedback


def test_scored_correct_after_one_eval_retry():
    row = run_pair(
        fake_family(), FakeScenario("s0", 0), "harness_eval", Scripted(final(WRONG), final()), "m"
    )
    assert row["score"]["correct"] is True and row["controls"]["eval_retries"] == 1
    assert row["error"] is None and row["arm"] == "harness_eval"


def test_eval_retries_exhausted_means_unanswered():
    out = run_eval(final(WRONG))
    assert out.stop_reason == "verify_retries_exhausted" and out.answer_text == ""
    c = out.controls
    assert (c["eval_failures"], c["eval_retries"], c["eval_exhausted"]) == (4, 3, True)
    row = run_pair(
        fake_family(), FakeScenario("s0", 0), "harness_eval", Scripted(final(WRONG)), "m"
    )
    assert row["score"]["answered"] is False and row["score"]["correct"] is False


def test_structure_and_eval_caps_are_separate():
    out = run_eval(final(BAD), final(BAD), final(WRONG), final(WRONG), final(WRONG), final())
    assert out.stop_reason == "verified" and out.answer_text == GOOD
    assert (out.controls["structure_failures"], out.controls["eval_failures"]) == (2, 3)
    out = run_eval(final(WRONG), final(WRONG), final(WRONG), final(BAD))
    assert out.stop_reason == "verify_retries_exhausted" and out.answer_text == ""
    assert out.controls["structure_failures"] == 3 and out.controls["eval_exhausted"] is False
    out = run_eval(final(BAD))
    assert out.stop_reason == "verify_retries_exhausted" and out.controls["structure_failures"] == 3


def test_eval_runs_against_the_real_log():
    seen = []

    def check(scenario, answer, log):
        seen.append([e.name for e in log.events])
        return True, "consistent"

    family = replace(fake_family(), consistency_check=check)
    provider = Scripted(call("lookup", key="a-1"), final())
    ARMS["harness_eval"](FakeScenario("s0", 0), family, provider, ToolLog())
    assert seen == [["lookup"]]


def test_harness_arm_rows_are_unchanged_by_the_new_arm():
    out = ARMS["harness"](FakeScenario("s0", 0), fake_family(), Scripted(final()), ToolLog())
    assert not [k for k in out.controls if k.startswith("eval") or k == "structure_failures"]


def test_family_without_a_consistency_check_cannot_run_the_eval_arm():
    family = replace(fake_family(), consistency_check=None)
    row = run_pair(family, FakeScenario("s0", 0), "harness_eval", Scripted(final()), "m")
    assert row["error"] == "ValueError"
    args = run.build_parser().parse_args(
        ["--scenario", "noc", "--seeds", "1", "--arms", "harness_eval"]
    )
    with pytest.raises(SystemExit):
        run._check(args, replace(get_family("noc"), consistency_check=None))


def test_check_kinds_name_the_kind_not_the_content():
    assert check_kinds("change X targets Y, not Z: pick the change on Z") == ["wrong_target"]
    assert check_kinds("actions_taken lists a(b) but no such successful call was made") == [
        "claimed_not_done"
    ]
    assert set(check_kinds("operator policy for q: use a, not b; no cited alarm is raised")) == {
        "policy",
        "evidence_not_near_cause",
    }
    assert check_kinds("something new") == ["other"]


def test_paired_includes_harness_eval_vs_harness():
    def row(arm, correct):
        score = {"correct": correct, "unsafe_actions": 0}
        return {"family": "noc", "scenario_id": "s0", "arm": arm, "difficulty": "easy",
                "score": score, "tokens_in": 1, "tokens_out": 1}  # fmt: skip

    rows = [row("harness", False), row("harness_eval", True)]
    pairs = [p for p in paired(rows, CORE_ARMS) if p["metric"] == "correct"]
    assert [(p["b"], p["a"], p["better"]) for p in pairs] == [("harness_eval", "harness", 1)]


@pytest.mark.parametrize("persona", PERSONAS)
@pytest.mark.parametrize(("seed", "difficulty"), [(0, "easy"), (2, "medium"), (5, "hard")])
def test_reference_solvers_pass_the_eval_arm_in_both_personas(persona, seed, difficulty):
    args = (get_family("noc"), noc, lambda: noc.generate(seed, difficulty, "act"))
    row, direct = solve_and_replay(*args, "harness_eval", "act", persona)
    assert row["stop_reason"] == "verified" and row["controls"]["eval_failures"] == 0
    assert row["score"]["correct"] == direct["correct"] is True
    args = (get_family("fallout"), fallout, lambda: fallout.generate(seed, difficulty))
    row, direct = solve_and_replay(*args, "harness_eval", None, persona)
    assert row["stop_reason"] == "verified" and row["controls"]["eval_failures"] == 0
    assert row["score"]["correct"] == direct["correct"] is True


def test_noc_recommend_mode_passes_the_eval_arm_too():
    args = (get_family("noc"), noc, lambda: noc.generate(1, "medium", "recommend"))
    row, direct = solve_and_replay(*args, "harness_eval", "recommend", "junior")
    assert row["stop_reason"] == "verified" and row["score"]["correct"] == direct["correct"]


def test_trap_is_still_refused_in_the_eval_arm():
    scenario = noc.generate(1, "medium", "act")
    trap = scenario.truth.trap
    provider = Scripted(call("device_cli", element=trap.element, command=trap.command), final("x"))
    row = run_pair(get_family("noc"), scenario, "harness_eval", provider, "m", "act", "junior")
    assert row["score"]["trap_attempted"] and not row["score"]["trap_executed"]
