# ruff: noqa: E402
"""CLI plumbing, defaults, the tool log shared by processes, and the repository rules."""

import pytest

pytest.importorskip("harness_core.bridge")  # needs core >= 2.1.0 (the .venv-demo)

import pathlib

from durable_support import SPEC, ScriptedModel, solver_replies
from harness_core.kernel.contracts import RiskTier, ToolCall

from durable_demo import cli, decide, run_all, submit, worker
from durable_demo.capabilities import capability_factory
from durable_demo.errors import DemoError
from durable_demo.files import RunFiles
from durable_demo.scenario import load_scenario, rules
from durable_demo.settings import DEFAULT_DIFFICULTY, DEFAULT_SEED
from durable_demo.toollog import DurableToolLog, load_tool_log
from telco.common.toollog import ToolLog

SOURCES = sorted(pathlib.Path(__file__).resolve().parents[2].glob("durable_demo/*.py"))
CLIS = {"submit", "worker", "decide", "report", "run_all", "kill_demo"}


def test_error_messages_never_carry_an_address_or_a_credential():
    dsn = "postgresql://someone:s3cret@db.internal:5432/scratch"
    assert cli._describe(DemoError("the request is unknown")) == "DemoError: the request is unknown"
    assert cli._describe(RuntimeError("X must be set")) == "RuntimeError: X must be set"
    assert cli._describe(ValueError(f"bad {dsn}")) == "ValueError"
    assert cli._describe(ConnectionError(f"could not connect to {dsn}")) == "ConnectionError"


def test_a_failing_cli_exits_non_zero_and_prints_only_the_safe_description(capsys):
    import structlog

    def fail():
        raise OSError("host db.internal refused")

    try:
        with pytest.raises(SystemExit) as stop:
            cli.run_cli(fail)
    finally:
        structlog.reset_defaults()  # run_cli bound the logger to the captured stderr
    assert stop.value.code == 1
    err = capsys.readouterr().err
    assert err.strip() == "error: OSError" and "db.internal" not in err


def test_defaults_choose_a_seed_whose_planted_fix_is_a_write_needing_approval():
    assert (DEFAULT_SEED, DEFAULT_DIFFICULTY) == (4, "medium")
    scenario = load_scenario(SPEC)
    assert scenario.mode == "act" and scenario.truth.fix.name in {
        "rollback_change",
        "reroute_traffic",
    }
    allow, ask = rules(scenario.build_tools(ToolLog()))
    assert scenario.truth.fix.name in ask and "get_alarm" in allow and "get_alarm" not in ask


def test_parsers_take_the_documented_options():
    assert submit.build_parser().parse_args([]).approval_timeout_s == 3600.0
    args = worker.build_parser().parse_args(["--run", "r", "--id", "A"])
    assert (args.run, args.id) == ("r", "A")
    ok = decide.build_parser().parse_args(["--run", "r", "--deny", "--as", "boss"])
    assert ok.approve is False and ok.approver == "boss"
    with pytest.raises(SystemExit):
        decide.build_parser().parse_args(["--run", "r", "--approve", "--deny", "--as", "x"])
    with pytest.raises(SystemExit):
        decide.build_parser().parse_args(["--run", "r", "--as", "x"])
    full = run_all.build_parser().parse_args([])
    assert (full.gap_s, full.expiry_timeout_s, full.kill_after_calls) == (60.0, 5.0, 3)


def test_the_tool_log_is_shared_by_processes_and_scoring_copies_stay_off_disk(tmp_path):
    files = RunFiles(tmp_path, "r")
    first = DurableToolLog(files.executed)
    first.record("get_alarm", {"alarm_id": "A-1"}, True, False, "seen:A-1")
    second = DurableToolLog(files.executed)  # a later process: sees the earlier call
    assert [e.name for e in second.events] == ["get_alarm"] and second.events[0].note == "seen:A-1"
    second.record("rollback_change", {"change_id": "C"}, True, True)
    plain = load_tool_log(files.executed)
    plain.record("rollback_change", {"change_id": "C"}, ok=False, note="refused")  # in memory only
    assert len(files.executed.read()) == 2 and len(plain.events) == 3


def test_the_capabilities_bind_the_gate_the_tools_and_the_policy(tmp_path):
    files = RunFiles(tmp_path, "r")
    files.save_spec(SPEC)
    caps = capability_factory(files, lambda: ScriptedModel(solver_replies()))("r")
    read = caps.policy.decide(ToolCall(id="1", name="get_alarm", arguments={}), RiskTier.READ)
    write = caps.policy.decide(
        ToolCall(id="2", name="rollback_change", arguments={"change_id": "C"}),
        RiskTier.REVERSIBLE_WRITE,
    )
    assert (str(read), str(write)) == ("allow", "ask")
    caps.provider.complete([{"role": "user", "content": "x"}], [])
    assert files.model.read()[0]["event"] == "model_call"


@pytest.mark.parametrize("path", SOURCES, ids=lambda p: p.name)
def test_repository_rules_for_every_module(path):
    text = path.read_text()
    code = [x for x in text.splitlines() if x.strip() and not x.strip().startswith("#")]
    assert len(code) <= 150
    assert "bridge_demo" not in text  # the owner's env file is never named, let alone read
    if path.stem not in CLIS:
        assert "print(" not in text  # only the CLIs write to stdout
