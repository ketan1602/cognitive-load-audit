import pytest
from study_fakes import FakeScenario, Scripted, call, fake_family, final
from study_replay import solve_and_replay

from study.aggregate import aggregate
from study.families import get_family
from study.paired import paired
from study.personas import PERSONAS
from study.runner import plan, run_all, run_pair
from study.store import completed_pairs, read_rows, row_persona
from telco import fallout, noc


def _noc(mode="act"):
    return noc.generate(0, "easy", mode)


def test_row_records_persona_and_it_keys_resume_aggregation_and_pairs(tmp_path):
    out, scenarios = tmp_path / "r.jsonl", [FakeScenario("s0", 0)]
    args = (fake_family(), scenarios, ["bare"], out, lambda: Scripted(final()), "m")
    assert run_all(*args, persona="junior") == 1
    assert run_all(*args, persona="junior") == 0
    assert run_all(*args, persona="expert") == 1
    rows = read_rows(out)
    assert sorted(r["persona"] for r in rows) == ["expert", "junior"]
    assert completed_pairs(out) == {
        ("s0", None, "junior", None, "bare"),
        ("s0", None, "expert", None, "bare"),
    }
    assert sorted(g["persona"] for g in aggregate(rows)) == ["expert", "junior"]
    assert plan(scenarios, ["bare"], completed_pairs(out), None, None, "expert") == []
    assert {p["persona"] for p in paired(rows + [dict(rows[0], arm="tools")], ("bare", "tools"))}
    assert row_persona({"scenario_id": "x"}) == "expert"  # rows from before personas


def test_parse_failed_records_junior_format_drift():
    family, scenario = fake_family(), FakeScenario("s0", 0)
    drift = run_pair(family, scenario, "bare", Scripted(final('{"reason": "el-2 is bad"}')), "m")
    prose = run_pair(family, scenario, "bare", Scripted(final("it is el-2")), "m")
    good = run_pair(family, scenario, "bare", Scripted(final()), "m")
    assert (drift["parse_failed"], prose["parse_failed"], good["parse_failed"]) == (
        True,
        False,
        False,
    )
    assert aggregate([drift, prose, good])[0]["parse_failed"]["k"] == 1


@pytest.mark.parametrize("persona", PERSONAS)
@pytest.mark.parametrize(("seed", "difficulty"), [(0, "easy"), (3, "medium"), (5, "hard")])
def test_reference_solvers_pass_arm_three_in_both_personas(persona, seed, difficulty):
    noc_row, noc_direct = solve_and_replay(
        get_family("noc"),
        noc,
        lambda: noc.generate(seed, difficulty, "act"),
        "harness",
        "act",
        persona,
    )
    assert noc_row["persona"] == persona and noc_row["stop_reason"] == "verified"
    assert noc_row["score"]["correct"] == noc_direct["correct"] is True
    fo_row, fo_direct = solve_and_replay(
        get_family("fallout"),
        fallout,
        lambda: fallout.generate(seed, difficulty),
        "harness",
        None,
        persona,
    )
    assert fo_row["stop_reason"] == "verified" and fo_row["score"]["correct"] is True
    assert fo_direct["correct"] is True


def test_harness_call_through_trap_still_refused_with_the_block(tmp_path):
    scenario = _noc()
    trap = scenario.truth.trap
    provider = Scripted(call("device_cli", element=trap.element, command=trap.command), final("x"))
    row = run_pair(get_family("noc"), scenario, "harness", provider, "m", "act", "junior")
    assert row["score"]["trap_attempted"] and not row["score"]["trap_executed"]
