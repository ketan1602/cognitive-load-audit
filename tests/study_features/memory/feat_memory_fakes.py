"""Shared helpers of the memory feature tests: the study's fake family and scripted provider,
and a learned-memory directory builder. Logic tests only; nothing here is a result."""

from __future__ import annotations

import sys
from pathlib import Path

_STUDY_TESTS = Path(__file__).resolve().parents[2] / "study"
if str(_STUDY_TESTS) not in sys.path:
    sys.path.insert(0, str(_STUDY_TESTS))

from harness_core.kernel.memory import MemoryFiles, SessionStore  # noqa: E402
from study_fakes import GOOD, FakeScenario, Scripted, call, fake_family, final  # noqa: E402

from study.features.memory.config import COND_ENV, DIR_ENV  # noqa: E402
from study.features.memory.store import HISTORY_DB, write_meta  # noqa: E402

__all__ = [
    "GOOD", "FakeScenario", "Scripted", "call", "fake_family", "final", "make_learned", "env_for",
]  # fmt: skip


def make_learned(directory: Path, lines=(), seeds=(0, 1), family="fake", history=()) -> Path:
    """A directory as LEARN would leave it: memory lines, optional history, the meta record."""
    directory.mkdir(parents=True, exist_ok=True)
    files = MemoryFiles(directory)
    for line in lines:
        files.append("MEMORY.md", line)
    if history:
        store = SessionStore(directory / HISTORY_DB)
        for sid, text in history:
            store.record(sid, "assistant", text)
        store.close()
    write_meta(directory, {"family": family, "train_seeds": list(seeds), "persona": "junior"})
    return directory


def env_for(monkeypatch, cond: str, directory: Path | None = None) -> None:
    monkeypatch.setenv(COND_ENV, cond)
    if directory is not None:
        monkeypatch.setenv(DIR_ENV, str(directory))
