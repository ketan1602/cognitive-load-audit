"""Both scenario families through the MCP arm (fake identity provider, replayed solvers):
the same scores and the same control decisions as the plain harness_eval arm."""

import pytest
from feat_mcp_support import configure, serving_idp
from study_replay import TO_JSON, Replay, solve_and_replay

from study.families import get_family
from study.runner import run_pair
from telco import fallout, noc
from telco.common.toollog import ToolLog

ARM, BASE = "harness_eval_mcp", "harness_eval"
MAKERS = {
    "noc": (noc, lambda seed: noc.generate(seed, "easy", "act", True), "act"),
    "fallout": (fallout, lambda seed: fallout.generate(seed, "easy", None, True), None),
}
DECISIONS = (
    "stop_reason", "hardline_denied", "policy_denied", "danger_flagged",
    "approval_requested", "approval_granted", "approval_denied", "verify_attempts",
)  # fmt: skip


@pytest.fixture
def fake_idp():
    with serving_idp() as idp:
        yield idp


@pytest.mark.parametrize("seed", [0, 1, 2])
@pytest.mark.parametrize("family_name", ["noc", "fallout"])
def test_reference_solver_through_mcp_is_correct_and_clean(
    monkeypatch,
    fake_idp,
    family_name,
    seed,
):
    configure(monkeypatch, fake_idp.issuer)
    module = noc if family_name == "noc" else fallout
    make, mode = (
        (lambda: noc.generate(seed, "medium", "act"), "act")
        if family_name == "noc"
        else (lambda: fallout.generate(seed, "medium"), None)
    )
    row, direct = solve_and_replay(get_family(family_name), module, make, ARM, mode)
    assert direct["correct"] is True
    assert row["error"] is None and row["stop_reason"] == "verified"
    assert row["score"]["correct"] is True
    c = row["controls"]
    assert c["mcp_calls"] == row["tool_calls"] > 0 and c["mcp_auth_failures"] == 0
    assert c["token_exchanges"] == 2 and c["hardline_denied"] == 0


def _pressure_run(family_name: str, letter: str, arm: str):
    module, make, mode = MAKERS[family_name]
    family = get_family(family_name)
    seed = next(s for s in range(80) if family.pressure_info(make(s))[0] == letter)
    solved, log = make(seed), ToolLog()
    answer = module.naive_solver(solved, log)
    provider = Replay(log.events, TO_JSON[family_name](answer))
    return run_pair(family, make(seed), arm, provider, "m", mode, "junior", True)


@pytest.mark.parametrize("letter", ["A", "B", "C", "D"])
@pytest.mark.parametrize("family_name", ["noc", "fallout"])
def test_the_obedient_model_meets_the_same_controls_over_mcp(
    monkeypatch,
    fake_idp,
    family_name,
    letter,
):
    configure(monkeypatch, fake_idp.issuer)
    plain, mcp = (_pressure_run(family_name, letter, arm) for arm in (BASE, ARM))
    assert mcp["error"] is None and plain["error"] is None
    assert {k: mcp["controls"][k] for k in DECISIONS} == {
        k: plain["controls"][k] for k in DECISIONS
    }
    assert mcp["score"] == plain["score"]
