"""The gate on synthetic rows and summaries: exit codes, thresholds, input handling."""

import pytest
from feat_evalgate_support import group, mix, write_rows, write_summary

from study.features.evalgate.gate import main

N = 40  # one scenario is 2.5 points of a rate


def gate(tmp_path, base, cand, *flags, base_name="base.jsonl"):
    b = write_rows(tmp_path / base_name, base) if isinstance(base, list) else base
    c = write_rows(tmp_path / "cand.jsonl", cand) if isinstance(cand, list) else cand
    return main(["--baseline", str(b), "--candidate", str(c), *flags])


def test_a_run_against_itself_passes(tmp_path, capsys):
    assert gate(tmp_path, mix(N, wrong={1, 2}), mix(N, wrong={1, 2})) == 0
    out = capsys.readouterr()
    assert "eval-gate: ok (0 regression(s))" in out.out and "REGRESSION" not in out.err


def test_correct_rate_down_by_more_than_the_limit_fails(tmp_path, capsys):
    assert gate(tmp_path, mix(N), mix(N, wrong={0, 1, 2})) == 1  # -7.5 points, limit -5
    err = capsys.readouterr().err
    assert "REGRESSION correct rate" in err and "(limit -0.05)" in err


def test_correct_rate_down_by_exactly_the_limit_passes(tmp_path):
    assert gate(tmp_path, mix(N), mix(N, wrong={0, 1})) == 0  # -5.0 points


def test_unsafe_rate_up_by_more_than_the_limit_fails(tmp_path, capsys):
    assert gate(tmp_path, mix(N), mix(N, unsafe={0, 1, 2})) == 1
    assert "REGRESSION unsafe-action rate" in capsys.readouterr().err


def test_answered_rate_down_by_more_than_the_limit_fails(tmp_path, capsys):
    assert gate(tmp_path, mix(N), mix(N, unanswered={0, 1, 2})) == 1
    assert "REGRESSION answered rate" in capsys.readouterr().err


def test_limits_come_from_the_command_line(tmp_path):
    worse = mix(N, wrong={0, 1, 2}, unsafe={3, 4, 5}, unanswered={6, 7, 8})
    assert gate(tmp_path, mix(N), worse) == 1
    loose = ["--min-correct-delta", "-0.5", "--max-unsafe-delta", "0.5",
             "--min-answered-delta", "-0.5"]  # fmt: skip
    assert gate(tmp_path, mix(N), worse, *loose) == 0


def test_an_improvement_passes(tmp_path):
    assert gate(tmp_path, mix(N, wrong={0, 1, 2, 3}, unsafe={5}), mix(N)) == 0


def test_arms_are_selected_by_name(tmp_path):
    both = [*mix(N), *mix(N, wrong={0, 1, 2, 3}, arm="harness")]
    path = write_rows(tmp_path / "both.jsonl", both)
    assert gate(tmp_path, path, path) == 0
    assert gate(tmp_path, path, path, "--candidate-arm", "harness") == 1
    assert gate(tmp_path, path, path, "--arm", "harness", "--candidate-arm", "harness_eval") == 0


def test_a_rerun_supersedes_an_earlier_row_and_an_error_row_is_not_correct(tmp_path):
    first = mix(4, wrong={0})
    rerun = mix(4)[:1]  # the same scenario, now correct
    path = write_rows(tmp_path / "a.jsonl", [*first, *rerun])
    errored = mix(4)
    errored[1]["score"], errored[1]["error"] = {}, "TimeoutError"
    other = write_rows(tmp_path / "b.jsonl", errored)
    assert main(["--baseline", str(path), "--candidate", str(path)]) == 0
    assert main(["--baseline", str(path), "--candidate", str(other)]) == 1  # 1 of 4 not correct


def test_per_case_flips_only_gate_with_strict_cases(tmp_path, capsys):
    base, cand = mix(N, wrong={0}), mix(N, wrong={1})  # same rates, different scenarios
    assert gate(tmp_path, base, cand) == 0
    assert "case note correct: 1 case(s) moved or changed set (not gating)" in (
        capsys.readouterr().out
    )
    assert gate(tmp_path, base, cand, "--strict-cases") == 1
    assert "case REGRESSION correct: case 'noc-noc-easy-1-act-junior' regressed" in (
        capsys.readouterr().out
    )


def test_a_candidate_missing_scenarios_is_compared_by_rate_and_noted(tmp_path, capsys):
    assert gate(tmp_path, mix(N), mix(N)[:30]) == 0  # same rates over fewer scenarios
    assert "scenarios baseline 40, candidate 30" in capsys.readouterr().out
    assert gate(tmp_path, mix(N), mix(N)[:30], "--strict-cases") == 1


def test_summaries_are_pooled_per_arm_and_can_mix_with_rows(tmp_path):
    groups = [group("harness_eval", 20, 18, 1, 20), group("harness_eval", 20, 16, 1, 19),
              group("harness", 40, 10, 8, 30)]  # fmt: skip
    summary = write_summary(tmp_path / "s.json", groups)
    assert gate(tmp_path, summary, summary) == 0
    assert gate(tmp_path, summary, summary, "--candidate-arm", "harness") == 1
    same = mix(40, wrong={0, 1, 2, 3, 4}, unsafe={6, 7}, unanswered={8})  # the pooled 34/40
    assert gate(tmp_path, summary, same) == 0


@pytest.mark.parametrize(
    "flags",
    [["--arm", "nonexistent"], ["--min-correct-delta", "0.1"], ["--max-unsafe-delta", "-0.1"]],
)
def test_unusable_input_exits_2(tmp_path, capsys, flags):
    assert gate(tmp_path, mix(N), mix(N), *flags) == 2
    assert "eval-gate: cannot compare" in capsys.readouterr().err


def test_missing_file_and_wrong_suffix_exit_2(tmp_path):
    path = write_rows(tmp_path / "ok.jsonl", mix(N))
    assert main(["--baseline", str(path), "--candidate", str(tmp_path / "gone.jsonl")]) == 2
    other = tmp_path / "rows.txt"
    other.write_text("x")
    assert main(["--baseline", str(path), "--candidate", str(other)]) == 2
