"""Configuration fault: a change on the aggregation router breaks its routing adjacency."""

from __future__ import annotations

from telco.noc.faults.base import Ctx, FaultPlan
from telco.noc.faults.common import region_sites, site_outage
from telco.noc.names import OWNERS, REGIONS
from telco.noc.records import Change, Fix
from telco.noc.timeutil import fmt, mins, secs


def plan(ctx: Ctx) -> FaultPlan:
    rng, b, t0 = ctx.rng, ctx.builder, ctx.t0
    code = rng.choice(REGIONS)[0]
    agg = f"AGG-{code}-01"
    cr = ctx.elements[f"LNK-{code}-01"].ends[1]
    start = t0 - mins(rng.randint(5, 8))
    owner = rng.choice(OWNERS)
    change = Change(
        ctx.change_id(),
        agg,
        f"Routing policy update on {agg}: adjust uplink area and hello timers",
        fmt(start),
        fmt(start + mins(2)),
        owner,
        ctx.rollback_id(),
    )
    stale = Change(
        ctx.change_id(),
        agg,
        f"Firmware patch on {agg}",
        fmt(t0 - mins(60 * 24 * 11)),
        fmt(t0 - mins(60 * 24 * 11 - 30)),
        rng.choice(OWNERS),
        ctx.rollback_id(),
    )
    commit = f"Configuration committed by {owner} (change {change.id})"
    b.add(start + mins(2), agg, "CONFIG_COMMIT", commit, role="support")
    b.add(
        t0,
        agg,
        "ROUTING_PEER_DOWN",
        f"OSPF adjacency to {cr} lost (area mismatch)",
        role="required",
    )
    sites = region_sites(ctx, code)
    for site in sites:
        site_outage(ctx, site, t0 + secs(5))
    return FaultPlan(
        "bad_config",
        "bad_config",
        agg,
        Fix("rollback_change", change.id),
        code,
        sites,
        [change, stale],
        [change.id],
    )
