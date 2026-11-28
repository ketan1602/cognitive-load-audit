import json

import pytest
from study_fakes import fake_family

from study import run
from study.families import Family, family_names, get_family, register_family


def test_parser_defaults_and_csv_options():
    args = run.build_parser().parse_args(
        ["--scenario", "noc", "--seeds", "3", "--difficulty", "easy,hard", "--arms", "bare,harness"]
    )
    assert args.difficulty == ("easy", "hard") and args.arms == ("bare", "harness")
    assert run.build_parser().parse_args(["--scenario", "noc", "--seeds", "1"]).difficulty is None
    assert args.workers == 4 and args.seed_start == 0 and args.limit_runs is None
    default = run.build_parser().parse_args(["--scenario", "fallout", "--seeds", "2"])
    assert default.arms == ("bare", "tools", "harness")


def _args(*extra):
    return run.build_parser().parse_args(["--scenario", "noc", "--seeds", "1", *extra])


def test_invalid_options_are_refused():
    noc = get_family("noc")
    for extra in (["--arms", "magic"], ["--difficulty", "nightmare"], ["--mode", "dream"]):
        with pytest.raises(SystemExit):
            run._check(_args(*extra), noc)
    with pytest.raises(SystemExit):
        run._check(run.build_parser().parse_args(["--scenario", "noc", "--seeds", "0"]), noc)


def test_difficulties_come_from_the_scenario_package():
    from telco.fallout.profile import PROFILES
    from telco.noc.levels import LEVELS

    noc, fallout = get_family("noc"), get_family("fallout")
    assert set(noc.difficulties) == set(LEVELS) and "storm" in noc.difficulties
    assert set(fallout.difficulties) == set(PROFILES)
    assert run._check(_args("--difficulty", "storm"), noc) == "act"
    with pytest.raises(SystemExit):  # a noc level is not a fallout level
        run._check(_args("--difficulty", "storm"), fallout)
    assert "storm" not in noc.default_difficulties


def test_mode_defaults_to_act_and_is_checked_against_the_family():
    assert run._check(_args(), get_family("noc")) == "act"
    assert run._check(_args("--mode", "recommend"), get_family("noc")) == "recommend"
    fallout_args = run.build_parser().parse_args(["--scenario", "fallout", "--seeds", "1"])
    assert run._check(fallout_args, get_family("fallout")) is None
    with pytest.raises(SystemExit):
        run._check(
            run.build_parser().parse_args(
                ["--scenario", "fallout", "--seeds", "1", "--mode", "act"]
            ),
            get_family("fallout"),
        )


def test_there_is_no_stub_or_dry_option():
    help_text = run.build_parser().format_help()
    assert "dry" not in help_text and "stub" not in help_text


def test_missing_model_configuration_stops_before_any_run(tmp_path, monkeypatch):
    for name in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)  # no .env here, and none is read
    with pytest.raises(SystemExit) as stop:
        run.main(["--scenario", "noc", "--seeds", "1"])
    assert "must be set" in str(stop.value)
    assert not list(tmp_path.iterdir())


def test_registry_and_unknown_family():
    register_family(fake_family())
    assert isinstance(get_family("fake"), Family) and "fake" in family_names()
    with pytest.raises(ValueError):
        get_family("nope")


def test_main_wires_family_provider_and_output(tmp_path, monkeypatch, capsys):
    from study_fakes import Scripted, final

    class FakeProvider:
        @classmethod
        def from_env(cls, **kw):
            assert kw == {"max_tokens": 8192}
            return Scripted(final())

    for name, value in (("LLM_API_KEY", "k"), ("LLM_BASE_URL", "u"), ("LLM_MODEL", "model-x")):
        monkeypatch.setenv(name, value)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(run, "OpenAICompatProvider", FakeProvider)
    out = tmp_path / "m" / "r.jsonl"
    argv = ["--scenario", "noc", "--seeds", "2", "--arms", "bare", "--difficulty", "easy"]
    assert run.main([*argv, "--out", str(out), "--workers", "2"]) == 0
    captured = capsys.readouterr()
    assert "2 runs appended" in captured.out and "[2/2] noc-easy-" in captured.err
    rows = [json.loads(line) for line in out.read_text().splitlines()]
    assert {r["scenario_id"] for r in rows} == {"noc-easy-0", "noc-easy-1"}
    assert {(r["persona"], r["model"], r["mode"]) for r in rows} == {("junior", "model-x", "act")}
    assert run.main([*argv, "--out", str(out)]) == 0  # resume: nothing left to run
    assert "0 runs appended" in capsys.readouterr().out


def test_persona_option_defaults_to_junior_and_rejects_unknown():
    parser = run.build_parser()
    assert parser.parse_args(["--scenario", "noc", "--seeds", "1"]).persona == "junior"
    assert parser.parse_args(["--scenario", "noc", "--seeds", "1", "--persona", "expert"]).persona
    with pytest.raises(SystemExit):
        parser.parse_args(["--scenario", "noc", "--seeds", "1", "--persona", "senior"])
