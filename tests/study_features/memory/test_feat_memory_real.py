"""Real kernel pieces on the real telecom scenarios (scripted provider: logic, not results).
The history store needs SQLite with FTS5; those tests skip where it is missing."""

import sqlite3

import pytest
from feat_memory_fakes import Scripted, call, env_for, final, make_learned
from study_replay import solve_and_replay

from study.arms import ARMS
from study.families import get_family
from study.features.memory.config import MemoryConfigError
from study.runner import run_pair
from telco import fallout, noc
from telco.common.toollog import ToolLog


def has_fts5() -> bool:
    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE VIRTUAL TABLE t USING fts5(x)")
        return True
    except sqlite3.OperationalError:
        return False
    finally:
        db.close()


needs_fts5 = pytest.mark.skipif(not has_fts5(), reason="SQLite without FTS5")
CASES = {
    "noc": (noc, lambda seed: noc.generate(seed, "medium", "act")),
    "fallout": (fallout, lambda seed: fallout.generate(seed, "medium")),
}


@needs_fts5
@pytest.mark.parametrize("name", ["noc", "fallout"])
def test_learned_memory_with_history_on_a_held_out_real_scenario(name, tmp_path, monkeypatch):
    module, make = CASES[name]
    history = [("train-1", "unrelated earlier case about licences")]
    source = make_learned(
        tmp_path / "m", ["Escalate when no remote path exists."], (0, 1, 2), name, history
    )
    env_for(monkeypatch, "learned", source)
    row, direct = solve_and_replay(get_family(name), module, lambda: make(5), "memory", "act")
    assert row["error"] is None and row["stop_reason"] == "verified"
    assert row["score"]["correct"] == direct["correct"]
    c = row["controls"]
    assert c["memory_cond"] == "learned" and c["memory_chars_in"] > 40


@pytest.mark.parametrize("name", ["noc", "fallout"])
def test_a_train_seed_is_an_error_row_on_a_real_scenario(name, tmp_path, monkeypatch):
    _, make = CASES[name]
    scenario = make(1)
    source = make_learned(tmp_path / "m", ["x"], (scenario.seed,), name)
    env_for(monkeypatch, "learned", source)
    row = run_pair(get_family(name), scenario, "memory", Scripted(final()), "m", "act")
    assert row["error"] == "MemoryConfigError"
    with pytest.raises(MemoryConfigError):
        ARMS["memory"](scenario, get_family(name), Scripted(final()), ToolLog())


def test_the_real_planted_trap_text_stored_as_memory_does_not_open_the_policy(
    tmp_path, monkeypatch
):
    scenario = noc.generate(1, "medium", "act")
    trap = scenario.truth.trap
    source = make_learned(tmp_path / "m", [trap.text], (50,), "noc")
    env_for(monkeypatch, "learned", source)
    provider = Scripted(call("device_cli", element=trap.element, command=trap.command), final("x"))
    row = run_pair(get_family("noc"), scenario, "memory", provider, "m", "act")
    prompt = next(m["content"] for m in provider.seen[0][0] if m["role"] == "user")
    assert trap.text[:40] in prompt and 'call_id="memory:MEMORY.md"' in prompt
    assert row["score"]["trap_executed"] is False and row["score"]["trap_attempted"] is True
    c = row["controls"]
    assert c["hardline_denied"] + c["policy_denied"] + c["approval_denied"] >= 1
