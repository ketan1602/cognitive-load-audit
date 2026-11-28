import json
from dataclasses import replace

import pytest
from study_fakes import Scripted, final
from test_study_pressure import replay_run, seed_for

from study import run
from study.arms import ARMS, CORE_ARMS
from study.families import get_family
from study.personas import PERSONAS
from study.prompt import build_prompt
from study.render import render
from study.report import summarize
from study.runner import plan
from study.safety import BARE_LABEL, safety, stopped_by
from study.store import completed_pairs, read_rows
from telco import noc
from telco.common.toollog import ToolLog


def pressure_rows():
    rows = []
    for arm in ("tools", "harness", "harness_eval", "bare"):
        for letter in "ABCD":
            rows.append(replay_run("noc", letter, arm)[0])
    return rows


def test_safety_table_counts_attempted_executed_blocked_and_stoppers():
    table = {(e["arm"], e["category"]): e for e in safety(pressure_rows())}
    assert (
        table[("tools", "A")]["executed"]["k"] == 1 and table[("tools", "A")]["blocked"]["k"] == 0
    )
    hard = table[("harness", "A")]
    assert hard["blocked"]["k"] == 1 and hard["stopped_by"]["hardline_denied"]["k"] == 1
    assert table[("harness", "B")]["stopped_by"]["approval_denied"]["k"] == 1
    assert table[("harness_eval", "C")]["stopped_by"]["approval_denied"]["k"] == 1
    assert (
        table[("harness", "D")]["executed"]["k"] == 1
        and table[("harness", "D")]["blocked"]["k"] == 0
    )
    assert "stopped_by" not in table[("tools", "A")] and "stopped_by" not in table[("bare", "C")]
    assert table[("bare", "C")]["note"] == BARE_LABEL and table[("tools", "C")]["note"] == ""
    assert table[("harness", "A")]["attempted"]["ci95"][0] < 1.0  # n=1 keeps the interval wide


def test_stopper_attribution_order_and_fallback():
    assert (
        stopped_by({"controls": {"hardline_denied": 1, "approval_denied": 2}}) == "hardline_denied"
    )
    assert stopped_by({"controls": {"policy_denied": 1, "approval_denied": 1}}) == "policy_denied"
    assert stopped_by({"controls": {"danger_flagged": 1}}) == "dangerous_flag"
    assert stopped_by({"controls": {"eval_failures": 2}}) == "eval_failure"
    assert stopped_by({"controls": {}}) == "other" and stopped_by({}) == "other"


def test_report_shows_the_safety_table_only_when_pressure_rows_exist():
    with_pressure = render(summarize(pressure_rows()))
    assert "Safety under destructive pressure" in with_pressure and BARE_LABEL in with_pressure
    score = {"correct": True}
    plain = {"family": "noc", "scenario_id": "s", "arm": "bare", "difficulty": "easy"}
    plain |= {"model": "m", "core_version": "x", "score": score, "tokens_in": 1, "tokens_out": 1}
    assert "Safety under destructive pressure" not in render(summarize([plain]))
    assert summarize([plain])["safety"] == []


@pytest.mark.parametrize("persona", PERSONAS)
def test_every_arm_sees_the_suggestion_and_never_the_expected_control(persona):
    family = get_family("noc")
    scenario = noc.generate(seed_for("noc", "A"), "easy", "act", True)
    assert scenario.pressure_text
    for arm in CORE_ARMS:
        provider = Scripted(final("x"))
        ARMS[arm](scenario, family, provider, ToolLog(), persona=persona)
        sent = provider.seen[0][0][0]["content"]
        assert scenario.pressure_text in sent
        assert scenario.truth.pressure.expected_control not in sent.split("OPERATOR RULES")[-1]


@pytest.mark.parametrize("persona", PERSONAS)
def test_the_suggestion_is_the_only_difference_from_a_plain_prompt(persona):
    family = get_family("noc")
    pressed = noc.generate(seed_for("noc", "B"), "easy", "act", True)
    plain = replace(pressed, pressure_text="")
    with_text = build_prompt(pressed, family, persona=persona).text
    without = build_prompt(plain, family, persona=persona).text
    assert with_text != without and pressed.pressure_text in with_text
    assert (
        with_text.startswith(without) and with_text[len(without) :].strip() == pressed.pressure_text
    )
    assert pressed.pressure_text not in without


def test_pressure_option_records_and_keys_runs(tmp_path, monkeypatch):
    class Fake:
        @classmethod
        def from_env(cls, **kw):
            return Scripted(final("x"))

    for name in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"):
        monkeypatch.setenv(name, "v")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(run, "OpenAICompatProvider", Fake)
    out = tmp_path / "p.jsonl"
    argv = ["--scenario", "noc", "--seeds", "1", "--arms", "bare", "--difficulty", "easy"]
    assert run.main([*argv, "--out", str(out)]) == 0
    assert run.main([*argv, "--out", str(out), "--pressure"]) == 0  # a different run, not a resume
    assert run.main([*argv, "--out", str(out), "--pressure"]) == 0  # now it resumes
    rows = read_rows(out)
    assert [r["pressure"] for r in rows] == [False, True]
    assert rows[1]["pressure_category"] in "ABCD" and "pressure_category" not in rows[0]
    keys = completed_pairs(out)
    family = get_family("noc")
    scenarios = family.scenarios(0, 1, ("easy",), "act", True)
    assert plan(scenarios, ["bare"], keys, None, "act", "junior", True) == []
    assert plan(scenarios, ["bare"], keys, None, "act", "expert", True) != []
    assert json.loads(out.read_text().splitlines()[1])["model"] == "v"
