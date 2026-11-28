"""The three network layers of the NOC world and the view one investigator is given of it.

A layer is a set of element kinds. A view keeps the full dependency table (so topology text stays
truthful) but only the alarms, changes and maintenance windows that belong to the layer."""

from __future__ import annotations

from dataclasses import replace

from telco.noc.world import World

LAYERS: dict[str, tuple[str, ...]] = {
    "radio": ("site", "power_feed"),
    "transport": ("agg_router", "link"),
    "core": ("core_router", "core_nf"),
}
DOMAINS = tuple(LAYERS)


def members(world: World, domain: str) -> frozenset[str]:
    """Ids of the elements in one layer."""
    kinds = LAYERS[domain]
    return frozenset(i for i, e in world.elements.items() if e.kind in kinds)


def domain_view(world: World, domain: str) -> World:
    """The world as one layer's investigator may read it. Runbooks stay with the parent."""
    ids = members(world, domain)
    return replace(
        world,
        alarms=[a for a in world.alarms if a.element in ids],
        changes=[c for c in world.changes if c.target in ids],
        windows=[w for w in world.windows if ids & set(w.scope)],
        runbooks=[],
    )
