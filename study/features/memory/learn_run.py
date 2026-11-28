"""The LEARN loop: the memory arm over TRAIN scenarios, one after another, on ONE directory that
the model's own memory writes accumulate in (through the kernel memory tools only)."""

from __future__ import annotations

import tempfile
from dataclasses import dataclass, replace
from pathlib import Path

from harness_core.kernel.memory.files import MEMORY, USER
from harness_core.logger import get_logger

from study.arms.harness import LIMITS
from study.features.memory.assembly import run_with_memory
from study.features.memory.config import LEARNED
from study.features.memory.learn_prompt import learn_note
from study.features.memory.store import ensure_fresh, write_meta
from study.features.memory.wiring import Memory
from telco.common.toollog import ToolLog

log = get_logger(__name__)
EXTRA_STEPS = 10  # room for the memory writes on top of the steps a test run gets


@dataclass
class LearnCost:
    runs: int = 0
    failed: int = 0
    steps: int = 0
    tool_calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    memory_chars: int = 0
    user_chars: int = 0
    history_messages: int = 0


def _learn_one(scenario, family, provider, memory, persona, max_chars, cost, use_history) -> None:
    limits = replace(LIMITS, max_steps=LIMITS.max_steps + EXTRA_STEPS)
    with tempfile.TemporaryDirectory(prefix="study-skills-") as skills:
        out, result = run_with_memory(
            scenario, family, provider, ToolLog(), memory, LEARNED, Path(skills), persona,
            limits, learn_note(max_chars),
        )  # fmt: skip
    cost.runs += 1
    cost.steps += out.steps
    cost.tool_calls += out.tool_calls
    cost.tokens_in += out.tokens_in
    cost.tokens_out += out.tokens_out
    if use_history:
        cost.history_messages += memory.record_history(scenario.id, result.messages)


def learn(
    family, scenarios, provider, directory: Path, *, persona, max_chars, history
) -> LearnCost:
    """Fill `directory` (must be new or empty); write the record that enforces held-out seeds."""
    ensure_fresh(directory)
    cost = LearnCost()
    with Memory(directory, max_chars, history=history) as memory:
        for scenario in scenarios:
            try:
                _learn_one(scenario, family, provider, memory, persona, max_chars, cost, history)
            except Exception as exc:  # noqa: BLE001 - counted and logged by type; the phase goes on
                cost.failed += 1
                log.error("learn_run_failed", scenario=scenario.id, error_type=type(exc).__name__)
        cost.memory_chars = len(memory.files.read(MEMORY))
        cost.user_chars = len(memory.files.read(USER))
    meta = {"family": family.name, "persona": persona, "history": history, "max_chars": max_chars}
    write_meta(directory, {**meta, "train_seeds": sorted({s.seed for s in scenarios})})
    return cost
