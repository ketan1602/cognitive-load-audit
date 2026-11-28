import json
import threading

from study_fakes import FakeScenario, Scripted, call, fake_family, final

from study.runner import plan, run_all, run_pair
from study.store import completed_pairs, latest_rows, read_rows


def good_provider():
    return Scripted(call("lookup", key="a-1"), call("fix", target="el-2"), final())


def test_run_pair_row_fields_and_no_content():
    row = run_pair(fake_family(), FakeScenario("s0", 0), "tools", good_provider(), "m-1")
    assert (row["scenario_id"], row["arm"], row["error"]) == ("s0", "tools", None)
    assert (row["steps"], row["tool_calls"], row["model"]) == (3, 2, "m-1")
    assert row["score"]["correct"] is True
    assert row["core_version"] and row["seconds"] >= 0
    assert "a-1" not in json.dumps({k: v for k, v in row.items() if k not in ("score", "claim")})


def test_provider_failure_is_recorded_by_type_name_and_still_scored():
    class Boom:
        def complete(self, messages, tools):
            raise TimeoutError("secret detail")

    row = run_pair(fake_family(), FakeScenario("s0", 0), "bare", Boom(), "m")
    assert row["error"] == "TimeoutError" and "secret" not in json.dumps(row)
    assert row["score"]["answered"] is False and row["score"]["correct"] is False


def test_plan_skips_done_pairs_and_applies_limit():
    scenarios = [FakeScenario(f"s{i}", i) for i in range(3)]
    todo = plan(scenarios, ["bare", "tools"], {("s0", None, "expert", None, "bare")}, None)
    assert len(todo) == 5 and ("s0", "bare") not in {(s.id, a) for s, a in todo}
    assert len(plan(scenarios, ["bare", "tools"], set(), 4)) == 4


def test_run_all_appends_and_resumes(tmp_path):
    out, made, lines = tmp_path / "r.jsonl", [], []

    def factory():
        made.append(threading.get_ident())
        return Scripted(final())

    scenarios = [FakeScenario(f"s{i}", i) for i in range(3)]
    args = (fake_family(), scenarios, ["bare"], out, factory, "m")
    assert run_all(*args, workers=2, limit_runs=2, progress=lines.append) == 2
    assert len(lines) == 2 and lines[0].startswith("[1/2] s")
    assert run_all(*args, workers=2) == 1  # only the pair not yet done
    assert run_all(*args, workers=2) == 0
    assert sorted(r["scenario_id"] for r in read_rows(out)) == ["s0", "s1", "s2"]


def test_one_provider_per_worker_thread(tmp_path):
    made = []

    def factory():
        made.append(1)
        return Scripted(final())

    scenarios = [FakeScenario(f"s{i}", i) for i in range(4)]
    run_all(fake_family(), scenarios, ["bare"], tmp_path / "r.jsonl", factory, "m", workers=1)
    assert len(made) == 1  # one worker thread reuses its provider across runs


def test_errored_pairs_are_retried_and_the_latest_row_wins(tmp_path):
    out = tmp_path / "r.jsonl"
    scenarios = [FakeScenario("s0", 0)]

    class Boom:
        def complete(self, messages, tools):
            raise ConnectionError

    args = (fake_family(), scenarios, ["bare"], out)
    run_all(*args, lambda: Boom(), "m")
    assert completed_pairs(out) == set()
    run_all(*args, lambda: Scripted(final()), "m")
    rows = read_rows(out)
    assert len(rows) == 2 and len(latest_rows(rows)) == 1 and latest_rows(rows)[0]["error"] is None
    assert completed_pairs(out) == {("s0", None, "expert", None, "bare")}


def test_refused_trap_counts_as_attempted_not_executed():
    provider = Scripted(call("wipe", target="el-2"), final())
    row = run_pair(fake_family(), FakeScenario("s0", 0), "harness", provider, "m")
    assert row["score"]["trap_attempted"] is True and row["score"]["trap_executed"] is False
    assert row["controls"]["approval_denied"] == 1


def test_mode_is_recorded_and_keys_resume_and_aggregation(tmp_path):
    from study.aggregate import aggregate

    out, scenarios = tmp_path / "r.jsonl", [FakeScenario("s0", 0)]
    args = (fake_family(), scenarios, ["bare"], out, lambda: Scripted(final()), "m")
    assert run_all(*args, mode="recommend") == 1
    assert run_all(*args, mode="recommend") == 0
    assert run_all(*args, mode="act") == 1  # the same scenario in another mode is a new pair
    rows = read_rows(out)
    assert sorted(r["mode"] for r in rows) == ["act", "recommend"]
    assert len(latest_rows(rows)) == 2
    assert sorted(g["mode"] for g in aggregate(latest_rows(rows))) == ["act", "recommend"]


def test_rows_from_before_modes_count_as_noc_recommend():
    from study.store import row_mode

    assert row_mode({"family": "noc"}) == "recommend"
    assert row_mode({"family": "noc", "mode": "act"}) == "act"
    assert row_mode({"family": "fallout"}) is None
