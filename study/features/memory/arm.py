"""Arm `memory`: harness_eval plus persistent memory, in one of three conditions.

 learned  the memory directory was written by an earlier LEARN phase (`study.features.memory.learn`)
          over TRAIN scenarios; this arm refuses any scenario whose seed was a train seed.
 seeded   a directory pre-written by the operator from public conventions (`seeded.py`).
 blank    memory tools present, nothing stored: separates the cost of having the tools from the
          effect of what is remembered. The baseline without any memory is the `harness_eval` arm.

The condition comes from `memory_cond` or env STUDY_MEMORY_COND (default blank), the learned
directory from `memory_dir` or env STUDY_MEMORY_DIR. Every run works on a private COPY of the
directory, so memory writes in the test phase never leak into the source or into another run.

Row controls (ints and short strings): memory_cond, memory_chars_in (characters memory added to
the prompt), memory_reads, memory_writes, history_searches (tool calls the model requested).
`steps` and `tool_calls` include the memory tool calls: subtract them to compare with harness_eval.

`ARM_NAME` is the generic arm; `EXTRA_ARMS` names the three conditions as separate arms, so rows of
different conditions never collide on (scenario, arm) in one output file."""

from __future__ import annotations

import tempfile
from collections.abc import Callable
from functools import partial
from pathlib import Path

from study.features.memory.config import (
    BLANK,
    LEARNED,
    MAX_CHARS,
    SEEDED,
    condition_of,
    directory_of,
)
from study.features.memory.seeded import build_seeded
from study.features.memory.store import assert_held_out, copy_memory, read_meta
from study.features.memory.wiring import Memory

ARM_NAME = "memory"


def _learned(family, scenario, source, target: Path) -> None:
    assert_held_out(read_meta(source), family.name, scenario)
    copy_memory(source, target)


def _seeded(family, scenario, source, target: Path) -> None:
    build_seeded(family.name, target)


def _blank(family, scenario, source, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)


PREPARE: dict[str, Callable] = {LEARNED: _learned, SEEDED: _seeded, BLANK: _blank}
NEEDS_SOURCE = (LEARNED,)


def run(
    scenario, family, provider, log, persona: str = "expert",
    memory_cond: str | None = None, memory_dir=None, **_,
):  # fmt: skip
    # imported here: `study.arms` imports this module while it is being built, and the assembly
    # needs `study.arms` itself, so a top-level import would be circular
    from study.features.memory.assembly import run_with_memory

    cond = condition_of(memory_cond)
    source = directory_of(memory_dir) if cond in NEEDS_SOURCE else None
    with tempfile.TemporaryDirectory(prefix="study-memory-") as work:
        root = Path(work)
        PREPARE[cond](family, scenario, source, root / "memory")
        with Memory.for_test(root / "memory", MAX_CHARS) as memory:
            out, _ = run_with_memory(
                scenario, family, provider, log, memory, cond, root / "skills", persona
            )
    return out


EXTRA_ARMS = {f"memory_{cond}": partial(run, memory_cond=cond) for cond in PREPARE}
