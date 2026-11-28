"""Domain-scoped READ tools: the standard NOC lookups bound to one layer's view of the world.

Each wrapper has its own name (`<domain>_<tool>`) so one registry holds every layer, and a child's
allow-list is what keeps the layers apart. Calls are logged under the original tool name in the
shared tool log, so the run's record counts what the investigators looked at."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from harness_core.kernel.tools import SchemaTool

from study.features.subagents.domains import DOMAINS, domain_view, members
from telco.common.toollog import ToolLog
from telco.noc.simulator import Simulator
from telco.noc.tools.alarms import GetAlarm, QueryAlarms
from telco.noc.tools.changes import GetChange, ListChanges
from telco.noc.tools.elements import GetElement
from telco.noc.world import World

INNER = (QueryAlarms, GetAlarm, GetElement, ListChanges, GetChange)
ELEMENT_ARGS = ("element", "element_id")


class DomainTool(SchemaTool):
    """One lookup, one layer. An element id outside the layer is answered as unknown."""

    def __init__(self, domain: str, inner, member_ids: frozenset[str]) -> None:
        super().__init__()
        self.domain, self._inner, self._members = domain, inner, member_ids
        self.name = f"{domain}_{inner.name}"
        self.description = f"[{domain} layer only] {inner.description}"
        self.parameters = inner.parameters
        self.risk = inner.risk

    def execute(self, arguments: Mapping[str, Any]) -> str:
        for key in ELEMENT_ARGS:
            value = arguments.get(key)
            if value is not None and value not in self._members:
                return f"error: unknown element '{value}' in the {self.domain} layer"
        return self._inner.execute(arguments)


def shared_sim(tools) -> Simulator:
    """The simulator the parent's own tools use, so children see the same live state."""
    return next(t.sim for t in tools if hasattr(t, "sim"))


def _scoped_sim(view: World, live: Simulator) -> Simulator:
    sim = Simulator(view)
    sim.destroyed, sim.rolled_back = live.destroyed, live.rolled_back
    return sim


def build_domain_tools(world: World, live: Simulator, log: ToolLog) -> dict[str, list[DomainTool]]:
    """layer -> its read tools. No write tool and no delegation tool is ever among them."""
    out = {}
    for domain in DOMAINS:
        sim, ids = _scoped_sim(domain_view(world, domain), live), members(world, domain)
        out[domain] = [DomainTool(domain, cls(sim, log), ids) for cls in INNER]
    return out
