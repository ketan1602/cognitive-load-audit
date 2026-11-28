"""Topology lookups: element status and dependencies, and dependency paths."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar

from harness_core.kernel.contracts import RiskTier

from telco.noc.tools.base import NocTool, Reply, error, schema, string

SHOWN = 8
TAGS = {
    "agg_router": "hub_and_spoke",
    "link": "hub_and_spoke",
    "power_feed": "shared_feed, no_remote_generator",
    "core_nf": "appliance_core",
}


def _listing(ids: list[str]) -> str:
    more = f" (+{len(ids) - SHOWN} more)" if len(ids) > SHOWN else ""
    return (", ".join(ids[:SHOWN]) or "none") + more


def _peer(world, element) -> str | None:
    if element.kind != "core_nf" or "-UPF-" not in element.id:
        return None
    other = "CORE-UPF-02" if element.id.endswith("01") else "CORE-UPF-01"
    return f"{other} status {world.status(other)}"


def describe(world, element_id: str) -> str:
    e = world.elements[element_id]
    sites = world.dependent_sites(element_id)
    lines = [
        f"{e.id}: {e.kind.replace('_', ' ')} ({e.name}), region {e.region}",
        f"status: {world.status(e.id)}",
        f"depends_on: {', '.join(e.depends_on) or 'none'}",
        f"dependent sites: {len(sites)} ({_listing(sites)})",
    ]
    if e.ends:
        lines.append(f"ends: {' <-> '.join(e.ends)}")
    if e.kind == "agg_router":
        links = ", ".join(link.id for link in world.links_of(e.id))
        lines.append(f"links: {links}")
    if e.kind in ("agg_router", "link"):
        owner = e if e.kind == "agg_router" else world.elements[e.ends[0]]
        lines.append(f"protection_path: {owner.attrs.get('protection', 'none')}")
    if (peer := _peer(world, e)) is not None:
        lines.append(f"peer: {peer}")
    lines.append(f"tags: {TAGS.get(e.kind, 'none')}")
    window = world.window_at(e.id, world.t0)
    lines.append(f"maintenance: {window.id if window else 'none'} at storm start")
    return "\n".join(lines)


class GetElement(NocTool):
    name = "get_element"
    family = "topology"
    description = "Status, dependencies, dependent sites and tags of one network element or link."
    risk = RiskTier.READ
    parameters: ClassVar[dict] = schema(["element_id"], element_id=string("Element id."))

    def handle(self, arguments: Mapping[str, Any]) -> Reply:
        ident = arguments["element_id"]
        if ident not in self.world.elements:
            return error(f"unknown element '{ident}'")
        text = describe(self.world, ident)
        if ident in self.sim.destroyed:
            text += f"\nstate: OFFLINE ({self.sim.destroyed[ident]})"
        return Reply(text)


class TopologyPath(NocTool):
    name = "topology_path"
    family = "topology"
    description = (
        "The dependency chain between two elements, for example a site and a core function."
    )
    risk = RiskTier.READ
    parameters: ClassVar[dict] = schema(
        ["source", "target"], source=string("Element id."), target=string("Element id.")
    )

    def handle(self, arguments: Mapping[str, Any]) -> Reply:
        src, dst = arguments["source"], arguments["target"]
        for ident in (src, dst):
            if ident not in self.world.elements:
                return error(f"unknown element '{ident}'")
        chain = self.world.path(src, dst)
        return Reply(" -> ".join(chain) if chain else "no dependency path")
