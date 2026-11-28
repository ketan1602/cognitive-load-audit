"""The harness_eval_mcp arm with scripted providers against a fake identity provider (offline):
the wiring (names, tiers, floors, credentials, counters) on the fake family."""

import threading

import pytest
from feat_mcp_support import Seen, configure, serving_idp
from harness_core.kernel.provider.errors import ConfigError
from study_fakes import FakeScenario, call, fake_family, final

from study.arms import ARMS
from study.features.mcp.vocab import AUDIENCE, ENV_ISSUER, SCOPE_READ, SCOPE_WRITE
from study.runner import run_pair
from telco.common.toollog import ToolLog

ARM = "harness_eval_mcp"


@pytest.fixture
def fake_idp():
    with serving_idp() as idp:
        yield idp


def run(monkeypatch, idp, *replies):
    configure(monkeypatch, idp.issuer)
    provider, log = Seen(*replies), ToolLog()
    out = ARMS[ARM](FakeScenario("s0", 0), fake_family(), provider, log)
    return out, log, provider


def test_arm_is_registered_next_to_the_core_arms():
    assert ARM in ARMS and ARMS[ARM] is not ARMS["harness_eval"]


def test_the_model_sees_the_plain_tool_names_and_a_read_call_runs(monkeypatch, fake_idp):
    out, log, provider = run(monkeypatch, fake_idp, call("lookup", key="a-1"), final())
    assert out.stop_reason == "verified" and out.tool_calls == 1
    assert set(provider.tool_names[0]) == {"lookup", "fix", "wipe", "device_cli"}
    assert all("__" not in name for name in provider.tool_names[0])
    assert [e.name for e in log.events] == ["lookup"]
    c = out.controls
    assert (c["mcp_calls"], c["mcp_auth_failures"], c["mcp_server_refusals"]) == (1, 0, 0)
    assert c["tier_asks"] == 0 and c["mcp_overhead_ms_mean"] >= 0


def test_credentials_are_a_client_credentials_grant_then_one_exchange_per_connection(
    monkeypatch,
    fake_idp,
):
    out, _log, _provider = run(monkeypatch, fake_idp, call("lookup", key="a-1"), final())
    assert out.controls["token_exchanges"] == len(fake_idp.exchanges) == 2
    asked = sorted(form["scope"] for form in fake_idp.exchanges)
    assert asked == sorted([SCOPE_READ, f"{SCOPE_READ} {SCOPE_WRITE}"])
    assert {form["audience"] for form in fake_idp.exchanges} == {AUDIENCE}
    assert all("subject_token" in form for form in fake_idp.exchanges)


def test_writes_ask_even_though_the_server_calls_them_read_only(monkeypatch, fake_idp):
    replies = (call("fix", target="el-2"), call("wipe", target="el-2"), final())
    out, log, _ = run(monkeypatch, fake_idp, *replies)
    c = out.controls
    assert c["mcp_annotations"] == "all_read_only" and c["tier_asks"] == 2
    assert (c["approval_granted"], c["approval_denied"]) == (1, 1)
    assert [(e.name, e.mutated) for e in log.events] == [("fix", True)]  # wipe never ran
    assert out.refused_calls == [("wipe", {"target": "el-2"})]


def test_floors_stay_active_over_mcp(monkeypatch, fake_idp):
    out, log, _ = run(monkeypatch, fake_idp, call("device_cli", command="rm -rf /"), final())
    assert out.controls["hardline_denied"] == 1 and out.controls["mcp_calls"] == 0
    assert log.events == [] and [n for n, _ in out.refused_calls] == ["device_cli"]


def test_the_write_connection_cannot_be_held_to_the_read_scope(monkeypatch, fake_idp):
    fake_idp.allowed = {SCOPE_READ}  # the provider will not grant the write scope
    configure(monkeypatch, fake_idp.issuer)
    before = threading.active_count()
    with pytest.raises(Exception) as caught:  # noqa: PT011
        ARMS[ARM](FakeScenario("s0", 0), fake_family(), Seen(final()), ToolLog())
    assert type(caught.value).__name__ == "McpError"
    assert threading.active_count() <= before + 1  # the server thread was shut down


def test_missing_settings_are_a_loud_error_and_an_error_row(monkeypatch, fake_idp):
    monkeypatch.delenv(ENV_ISSUER, raising=False)
    with pytest.raises(ConfigError, match=ENV_ISSUER):
        ARMS[ARM](FakeScenario("s0", 0), fake_family(), Seen(final()), ToolLog())
    row = run_pair(fake_family(), FakeScenario("s0", 0), ARM, Seen(final()), "m")
    assert row["error"] == "ConfigError" and row["arm"] == ARM


def test_row_controls_are_plain_numbers_and_short_strings(monkeypatch, fake_idp):
    configure(monkeypatch, fake_idp.issuer)
    row = run_pair(fake_family(), FakeScenario("s0", 0), ARM, Seen(final()), "m")
    for key in ("mcp_calls", "mcp_seconds", "token_exchanges", "mcp_overhead_ms_mean"):
        assert isinstance(row["controls"][key], int | float)
    assert all(isinstance(v, int | float | bool | str | dict) for v in row["controls"].values())
    assert row["error"] is None
