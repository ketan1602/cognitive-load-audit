"""The memory directory on disk: isolation (a copy per run) and the LEARN record that enforces
train/test separation. Files besides MEMORY.md and USER.md are the history database and the meta
record; nothing here holds scenario truth."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from study.features.memory.config import MemoryConfigError

HISTORY_DB = "history.db"
META = "learn_meta.json"
COPIED = ("MEMORY.md", "USER.md", HISTORY_DB, META)


def copy_memory(source: Path, target: Path) -> None:
    """A private copy for one run: its memory writes can never reach the source or another run."""
    target.mkdir(parents=True, exist_ok=True)
    for name in COPIED:
        path = source / name
        if path.is_file() and not path.is_symlink():
            shutil.copy2(path, target / name)


def ensure_fresh(directory: Path) -> None:
    """LEARN starts from nothing: a directory that already holds files would contaminate it."""
    directory.mkdir(parents=True, exist_ok=True)
    if any(directory.iterdir()):
        raise MemoryConfigError(f"learn directory '{directory}' must be new or empty")


def write_meta(directory: Path, meta: dict) -> None:
    (directory / META).write_text(json.dumps(meta, sort_keys=True), encoding="utf-8")


def read_meta(directory: Path) -> dict:
    path = directory / META
    if not path.is_file():
        raise MemoryConfigError(f"'{directory}' has no {META}: it was not produced by learn")
    return json.loads(path.read_text(encoding="utf-8"))


def overlap(train_seeds, test_seeds) -> list[int]:
    return sorted(set(train_seeds) & set(test_seeds))


def assert_held_out(meta: dict, family_name: str, scenario) -> None:
    """A held-out scenario must come from a seed the LEARN phase never saw."""
    if meta.get("family") != family_name:
        raise MemoryConfigError(f"memory was learned on '{meta.get('family')}', not {family_name}")
    if scenario.seed in set(meta.get("train_seeds", ())):
        raise MemoryConfigError(f"seed {scenario.seed} was a train seed: not held out")
