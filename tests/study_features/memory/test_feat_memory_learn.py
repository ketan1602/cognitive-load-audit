import pytest
from feat_memory_fakes import GOOD, FakeScenario, Scripted, call, fake_family, final

from study import families
from study.arms import ARMS
from study.features.memory import learn as cli
from study.features.memory.config import MAX_CHARS, MemoryConfigError
from study.features.memory.learn_run import learn
from study.features.memory.store import HISTORY_DB, META, read_meta
from telco.common.toollog import ToolLog


class Learner:
    """Per run: write one lesson, then answer. Optionally fails on one numbered run."""

    def __init__(self, fail_on: int | None = None) -> None:
        self.runs, self.fail_on, self.first_prompts = 0, fail_on, []

    def complete(self, messages, tools):
        if messages[-1]["role"] == "user" and len(messages) == 1:
            self.runs += 1
            self.first_prompts.append(messages[0]["content"])
            if self.runs == self.fail_on:
                raise RuntimeError("endpoint down")
        if messages[-1]["role"] == "tool":
            return final()
        return call("memory_write", text=f"general lesson number {self.runs}")


def scenarios(count: int) -> list:
    return [FakeScenario(f"s{i}", i) for i in range(count)]


def run_learn(tmp_path, provider, count=3, history=True):
    return learn(
        fake_family(), scenarios(count), provider, tmp_path / "mem",
        persona="junior", max_chars=MAX_CHARS, history=history,
    )  # fmt: skip


def test_learn_writes_lessons_through_the_memory_tools_and_records_the_seeds(tmp_path):
    provider = Learner()
    cost = run_learn(tmp_path, provider)
    text = (tmp_path / "mem" / "MEMORY.md").read_text()
    assert [f"general lesson number {n}" in text for n in (1, 2, 3)] == [True] * 3
    assert (cost.runs, cost.failed, cost.memory_chars) == (3, 0, len(text))
    assert cost.tokens_in > 0 and cost.tokens_out > 0 and cost.steps >= 6
    meta = read_meta(tmp_path / "mem")
    assert meta["train_seeds"] == [0, 1, 2] and meta["family"] == "fake"
    assert meta["max_chars"] == MAX_CHARS and (tmp_path / "mem" / META).is_file()


def test_learn_instruction_is_appended_to_the_operator_block(tmp_path):
    provider = Learner()
    run_learn(tmp_path, provider, count=2)
    first, second = provider.first_prompts
    assert "LEARNING RUN" in first and f"under {MAX_CHARS} characters" in first
    assert first.index("OPERATOR RULES") < first.index("LEARNING RUN")
    assert "Never record answers, ids" in first
    assert "general lesson number 1" not in first and "general lesson number 1" in second


def test_learn_keeps_a_searchable_history_unless_told_not_to(tmp_path):
    cost = run_learn(tmp_path / "a", Learner())
    assert cost.history_messages > 0 and (tmp_path / "a" / "mem" / HISTORY_DB).is_file()
    cost = run_learn(tmp_path / "b", Learner(), history=False)
    assert cost.history_messages == 0 and not (tmp_path / "b" / "mem" / HISTORY_DB).exists()


def test_a_failed_train_run_is_counted_and_the_phase_goes_on(tmp_path):
    cost = run_learn(tmp_path, Learner(fail_on=2))
    assert (cost.runs, cost.failed) == (2, 1)


def test_learn_refuses_a_directory_that_already_has_files(tmp_path):
    (tmp_path / "mem").mkdir()
    (tmp_path / "mem" / "MEMORY.md").write_text("old\n")
    with pytest.raises(MemoryConfigError, match="new or empty"):
        run_learn(tmp_path, Learner())


@pytest.fixture
def fake_registered(monkeypatch):
    monkeypatch.setitem(families._REGISTRY, "fake", fake_family())


def argv(tmp_path, *extra, train=2, start=0):
    return [
        "--scenario", "fake", "--train", str(train), "--seed-start", str(start),
        "--dir", str(tmp_path / "mem"), *extra,
    ]  # fmt: skip


def test_cli_learn_then_held_out_arm_end_to_end(tmp_path, fake_registered, monkeypatch, capsys):
    assert cli.main(argv(tmp_path), provider=Learner()) == 0
    printed = capsys.readouterr().out
    assert "learn: 2 runs (0 failed)" in printed and "MEMORY.md" in printed
    seen = Scripted(final())
    out = ARMS["memory"](
        FakeScenario("s7", 7), fake_family(), seen, ToolLog(), memory_cond="learned",
        memory_dir=tmp_path / "mem",
    )  # fmt: skip
    assert out.answer_text == GOOD and "general lesson number 1" in seen.seen[0][0][0]["content"]
    with pytest.raises(MemoryConfigError, match="train seed"):
        ARMS["memory"](
            FakeScenario("s1", 1), fake_family(), Scripted(final()), ToolLog(),
            memory_cond="learned", memory_dir=tmp_path / "mem",
        )  # fmt: skip


def test_cli_fails_early_when_test_seeds_overlap_train_seeds(tmp_path, fake_registered):
    extra = ["--test-seed-start", "1", "--test-seeds", "3"]
    with pytest.raises(MemoryConfigError, match="overlap"):
        cli.main(argv(tmp_path, *extra), provider=Learner())
    assert not (tmp_path / "mem").exists()
    ok = ["--test-seed-start", "10", "--test-seeds", "3"]
    assert cli.main(argv(tmp_path, *ok), provider=Learner()) == 0
    with pytest.raises(MemoryConfigError, match="go together"):
        cli.main(argv(tmp_path / "x", "--test-seeds", "3"), provider=Learner())
