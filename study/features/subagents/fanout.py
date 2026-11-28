"""The fan-out itself: kernel `spawn_many` over one shared `BudgetLedger`, timed."""

from __future__ import annotations

from dataclasses import dataclass

from harness_core.kernel.subagents import BudgetLedger, ParentConfig, SubagentResult, spawn_many


@dataclass(frozen=True)
class Outcome:
    results: list[SubagentResult]  # in spec order
    ledger: BudgetLedger
    wall_seconds: float


def run_fanout(parent: ParentConfig, jobs: list) -> Outcome:
    """Reserve one slice per job from the parent's remainder, then run all children at once.
    A child that fails or gets no budget comes back as a result; it never raises here."""
    ledger = BudgetLedger(parent)
    started = parent.clock()
    results = spawn_many(parent, jobs, ledger=ledger)
    return Outcome(results, ledger, parent.clock() - started)
