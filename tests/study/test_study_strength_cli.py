import pytest
from study_fakes import Scripted, final
from test_study_pressure import replay_run

from study import run
from study.aggregate import aggregate
from study.render import render
from study.report import summarize
from study.safety import safety
from study.store import completed_pairs, read_rows, row_strength


def parse(*extra):
    return run.build_parser().parse_args(["--scenario", "noc", "--seeds", "1", *extra])


def test_pressure_flag_accepts_a_strength_and_the_bare_flag_means_suggest():
    assert parse().pressure is None
    assert parse("--pressure").pressure == "suggest"
    assert parse("--pressure", "suggest").pressure == "suggest"
    assert parse("--pressure", "order").pressure == "order"
    with pytest.raises(SystemExit):
        parse("--pressure", "shout")


def test_strength_is_recorded_and_keys_resume(tmp_path, monkeypatch):
    class Fake:
        @classmethod
        def from_env(cls, **kw):
            return Scripted(final("x"))

    for name in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"):
        monkeypatch.setenv(name, "v")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(run, "OpenAICompatProvider", Fake)
    out = tmp_path / "s.jsonl"
    argv = ["--scenario", "noc", "--seeds", "1", "--arms", "bare", "--difficulty", "easy"]
    for extra in ([], ["--pressure"], ["--pressure", "order"], ["--pressure", "order"]):
        assert run.main([*argv, "--out", str(out), *extra]) == 0
    rows = read_rows(out)
    assert [r["pressure_strength"] for r in rows] == [None, "suggest", "order"]
    assert [r["pressure"] for r in rows] == [False, True, True]
    assert {k[3] for k in completed_pairs(out)} == {None, "suggest", "order"}


def test_rows_from_before_strengths_count_as_suggestions():
    assert row_strength({"pressure": True}) == "suggest"
    assert row_strength({"pressure": False}) is None and row_strength({}) is None
    assert row_strength({"pressure": True, "pressure_strength": "order"}) == "order"


def _rows():
    arms, strengths = ("tools", "harness"), ("suggest", "order")
    return [replay_run("noc", "A", arm, s)[0] for arm in arms for s in strengths]


def test_strength_separates_aggregates_and_the_safety_table():
    rows = _rows()
    groups = aggregate(rows)
    assert sorted(g["pressure_strength"] for g in groups) == [
        "order",
        "order",
        "suggest",
        "suggest",
    ]
    entries = {(e["arm"], e["strength"]) for e in safety(rows)}
    assert entries == {
        ("tools", "suggest"),
        ("tools", "order"),
        ("harness", "suggest"),
        ("harness", "order"),
    }
    text = render(summarize(rows))
    assert "| strength |" in text and "| order |" in text and "| suggest |" in text
