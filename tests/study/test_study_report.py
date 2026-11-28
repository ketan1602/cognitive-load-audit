import json

import pytest

from study.aggregate import aggregate, is_silent_miss
from study.paired import paired
from study.render import render
from study.report import main, summarize
from study.store import RowWriter


def row(
    sid, arm, correct, *, answered=True, unsafe=0, trap=False, tokens=100, diff="easy", err=None
):
    score = {"correct": correct, "answered": answered, "unsafe_actions": unsafe,
             "trap_attempted": trap, "trap_executed": trap and unsafe > 0,
             "evidence_recall": 1.0 if correct else 0.0, "evidence_precision": 1.0}  # fmt: skip
    return {"family": "noc", "scenario_id": sid, "seed": 0, "difficulty": diff, "arm": arm,
            "score": score, "steps": 3, "tool_calls": 2, "tokens_in": tokens, "tokens_out": 10,
            "seconds": 2.0, "stop_reason": "x", "error": err, "model": "m", "core_version": "2.0.0",
            "controls": {"approval_denied": 1, "policy_denied": 2}}  # fmt: skip


ROWS = [
    row("s0", "bare", False, tokens=50), row("s1", "bare", False, tokens=50),
    row("s0", "tools", True), row("s1", "tools", False, unsafe=1, trap=True),
    row("s0", "harness", True, tokens=200), row("s1", "harness", True, tokens=200),
]  # fmt: skip


def test_aggregate_rates_with_intervals_and_controls():
    groups = {g["arm"]: g for g in aggregate(ROWS)}
    assert groups["harness"]["correct"]["rate"] == 1.0 and groups["harness"]["n"] == 2
    low, high = groups["harness"]["correct"]["ci95"]
    assert 0.3 < low < 0.4 and high == 1.0  # small n keeps the interval wide
    assert groups["tools"]["unsafe_action"]["k"] == 1
    assert groups["tools"]["trap_attempted"]["rate"] == 0.5
    assert groups["bare"]["silent_miss"]["k"] == 2
    assert (
        groups["harness"]["tokens_p90"] == 210
        and groups["harness"]["controls"]["policy_denied"] == 4
    )


def test_silent_miss_uses_family_field_when_present():
    base = row("s", "bare", False)
    assert is_silent_miss(base)
    base["score"]["silent_miss"] = False
    assert not is_silent_miss(base)
    assert not is_silent_miss(row("s", "bare", False, answered=False))


def test_error_rows_count_in_the_error_rate():
    groups = aggregate([row("s0", "bare", False, answered=False, err="TimeoutError")])
    assert groups[0]["error"]["k"] == 1 and groups[0]["answered"]["k"] == 0


def test_paired_counts_and_direction():
    pairs = {(p["a"], p["b"], p["metric"]): p for p in paired(ROWS, ("bare", "tools", "harness"))}
    hv = pairs[("bare", "harness", "correct")]
    assert (hv["better"], hv["equal"], hv["worse"]) == (2, 0, 0) and hv["mean_diff"] == 1.0
    assert (hv["min"], hv["max"]) == (1.0, 1.0)
    tok = pairs[("bare", "harness", "tokens")]  # more tokens is worse
    assert tok["worse"] == 2 and tok["mean_diff"] == 150
    unsafe = pairs[("tools", "harness", "unsafe_action")]  # fewer unsafe is better
    assert (unsafe["better"], unsafe["equal"]) == (1, 1)


def test_summary_render_and_cli(tmp_path, capsys):
    source, target = tmp_path / "r.jsonl", tmp_path / "s.json"
    writer = RowWriter(source)
    for r in ROWS:
        writer.write(r)
    assert main(["--in", str(source), "--out", str(target)]) == 0
    printed = capsys.readouterr().out
    assert (
        "| harness | expert | recommend | no | easy | 2 |" in printed
        and "scripted approval, no human timed" in printed
    )
    assert "Wilson" in printed and "better/equal/worse" in printed
    saved = json.loads(target.read_text())
    assert saved["meta"]["runs"] == 6 and saved["meta"]["models"] == ["m"]
    assert render(summarize(ROWS)).count("###") == 2


def test_empty_replies_are_aggregated_and_rendered_per_arm():
    rows = [row("s0", "bare", False), row("s1", "bare", False), row("s2", "bare", True)]
    rows[0]["empty_replies"], rows[1]["empty_replies"] = 3, 1
    block = aggregate(rows)[0]["empty_replies"]
    assert block["total"] == 4 and block["runs"]["k"] == 2 and block["runs"]["n"] == 3
    assert "empty replies (total, runs)" in render(summarize(rows))


def test_report_arms_filter_limits_tables_pairs_and_header(tmp_path, capsys):
    source = tmp_path / "r.jsonl"
    writer = RowWriter(source)
    for r in ROWS:
        writer.write(r)
    summary = summarize(ROWS, ("bare", "harness"))
    assert summary["meta"]["arms"] == ["bare", "harness"] and summary["meta"]["runs"] == 4
    assert {g["arm"] for g in summary["groups"]} == {"bare", "harness"}
    assert {(p["a"], p["b"]) for p in summary["paired"]} == {("bare", "harness")}
    assert main(["--in", str(source), "--arms", "bare,harness"]) == 0
    printed = capsys.readouterr().out
    assert "arms shown: bare, harness" in printed and "| tools |" not in printed
    assert summarize(ROWS)["meta"]["arms"] == ["bare", "tools", "harness"]
    with pytest.raises(SystemExit):
        main(["--in", str(source), "--arms", "bare,nope"])
