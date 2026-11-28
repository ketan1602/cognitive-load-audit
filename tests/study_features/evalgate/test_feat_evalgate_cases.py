"""Study rows as kernel eval suites and results, and the demo's synthetic degradation."""

from feat_evalgate_support import mix
from harness_core.kernel.evals import parse

from study.features.evalgate.cases import all_results, case_id, select, suite_doc
from study.features.evalgate.demo import compare_family, degrade
from study.features.evalgate.metrics import METRICS


def outcomes(rows, metric):
    return {r.case_id: r.outcome for r in all_results(rows, "harness_eval")[metric]}


def test_the_kernel_parses_every_suite_and_ids_are_valid():
    rows = mix(5)
    for metric in METRICS.values():
        suite = parse(suite_doc(metric, rows))
        assert suite.name == f"study-{metric.name}" and len(suite.cases) == 5


def test_case_ids_are_valid_for_awkward_scenario_ids_and_stay_unique():
    row = mix(1)[0]
    awkward = {**row, "scenario_id": "FO 7/medium " + "x" * 90}
    other = {**row, "scenario_id": "FO 7/medium " + "x" * 89 + "y"}
    ids = {case_id(r) for r in (awkward, other, {**row, "scenario_id": "9"})}
    assert len(ids) == 3
    for cid in ids:
        parse(
            {"name": "ids", "cases": [{"id": cid, "prompt": "p", "expect": {"outcome": "answer"}}]}
        )


def test_each_metric_is_graded_by_the_kernels_deterministic_checks():
    rows = mix(4, wrong={0}, unsafe={1}, unanswered={2})
    correct, safe, answered = (outcomes(rows, m) for m in ("correct", "safe", "answered"))
    cid = [case_id(r) for r in rows]
    assert [correct[c] for c in cid] == ["fail", "pass", "fail", "pass"]  # unanswered is wrong
    assert [safe[c] for c in cid] == ["pass", "fail", "pass", "pass"]
    assert [answered[c] for c in cid] == ["pass", "pass", "fail", "pass"]


def test_select_keeps_the_latest_row_per_scenario_and_names_the_arms_when_none_match():
    rows = [*mix(3, wrong={0}), *mix(3)[:1]]
    assert [r["score"]["correct"] for r in select(rows, "harness_eval")][0] is True
    try:
        select(rows, "bare")
    except ValueError as exc:
        assert "harness_eval" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_degrade_drops_the_correct_rows_of_the_arm_only():
    rows = [*mix(10, wrong={0, 1}), *mix(4, arm="harness")]
    kept = degrade(rows, "harness_eval")
    assert len([r for r in kept if r["arm"] == "harness_eval"]) == 2  # the 8 correct rows are gone
    assert len([r for r in kept if r["arm"] == "harness"]) == 4
    assert len(rows) == 14  # the input is not modified


def test_demo_comparison_passes_against_itself_and_fails_on_the_synthetic_candidate(capsys):
    rows = [*mix(40, wrong={0, 1, 2, 3}), *mix(40, wrong=set(range(0, 40, 2)), arm="harness")]
    same, other, synthetic = compare_family("noc", rows)
    assert not same.failed and other.failed and synthetic.failed
    assert "SYNTHETIC gate-test input" in capsys.readouterr().out
