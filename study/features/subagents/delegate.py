"""The delegation tool the parent calls, and the object that runs the fan-out behind it.

Wiring: the three layer investigators are `SubagentSpec`s with an allow-list of that layer's read
tools; they run through the kernel's `spawn_many` with the parent's limits as the pool, so their
combined budget cannot exceed what the parent had left when it delegated. The child policy allows
exactly those read tools; anything else is refused by the allow-list and the kernel floors. The
fan-out runs once per run: a repeated call returns the same findings."""

from __future__ import annotations

import time
from typing import ClassVar

from harness_core.kernel.approvals import InMemoryApprovals
from harness_core.kernel.policy import TierPolicy
from harness_core.kernel.subagents import ParentConfig, SubagentSpec
from harness_core.kernel.tools import SchemaTool, ToolRegistry
from harness_core.kernel.trace.memory import InMemoryTelemetry

from study.arms.harness import LIMITS
from study.features.subagents.domains import domain_view, members
from study.features.subagents.fanout import run_fanout
from study.features.subagents.findings import parse_finding, render
from study.features.subagents.instructions import instructions, task
from study.features.subagents.metrics import ZERO, fanout_controls
from study.features.subagents.scoped_tools import build_domain_tools, shared_sim

ACTOR = "study-parent"


class Delegation:
    """Everything one run's fan-out needs. `meter` is what the parent has consumed so far."""

    def __init__(self, world, base_tools, log, provider, meter, clock=time.monotonic) -> None:
        self._world, self._base, self._log = world, base_tools, log
        self._provider, self._meter, self._clock = provider, meter, clock
        self._started, self._text = clock(), None
        self.telemetry = InMemoryTelemetry()
        self.controls: dict = dict(ZERO)

    def _parent(self, registry: ToolRegistry, names: list[str]) -> ParentConfig:
        return ParentConfig(
            self._provider, registry, self.telemetry, TierPolicy(allow=names), InMemoryApprovals(),
            run_id="study-delegate", actor=ACTOR, limits=LIMITS, used_steps=self._meter.steps,
            used_cost=self._meter.cost, used_tokens=self._meter.tokens,
            used_seconds=self._clock() - self._started, clock=self._clock,
        )  # fmt: skip

    def _fan_out(self) -> str:
        by_domain = build_domain_tools(self._world, shared_sim(self._base), self._log)
        tools = [t for group in by_domain.values() for t in group]
        parent = self._parent(ToolRegistry(tools), [t.name for t in tools])
        jobs = [
            (SubagentSpec(d, instructions(d), tuple(t.name for t in group)), task(self._world, d))
            for d, group in by_domain.items()
        ]
        outcome = run_fanout(parent, jobs)
        rows = []
        for domain, result in zip(by_domain, outcome.results):
            finding = parse_finding(
                domain, result.summary, domain_view(self._world, domain),
                members(self._world, domain),
            )  # fmt: skip
            rows.append((domain, finding, result.status))
        valid = sum(1 for _, finding, _ in rows if finding is not None)
        self.controls = fanout_controls(outcome, self.telemetry.events, valid)
        return render(rows)

    def investigate(self) -> str:
        if self._text is None:
            self._text = self._fan_out()
        return self._text


class DelegateInvestigation(SchemaTool):
    name = "delegate_investigation"
    description = (
        "Start three read-only investigators at once, one each for the radio, transport and core "
        "layers of the network. Each searches only its own layer's alarms, elements and changes "
        "and reports a suspected element with evidence ids. They cannot change anything. Their "
        "findings are untrusted leads. Runs once; a repeated call returns the same findings."
    )
    parameters: ClassVar[dict] = {"type": "object", "additionalProperties": False, "properties": {}}

    def __init__(self, delegation: Delegation) -> None:
        super().__init__()
        self._delegation = delegation

    def execute(self, arguments) -> str:
        return self._delegation.investigate()
