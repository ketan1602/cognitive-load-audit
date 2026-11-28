"""Transport fault: the uplink is cut. Protected regions can reroute; the others escalate."""

from __future__ import annotations

from telco.noc.faults.base import Ctx, FaultPlan
from telco.noc.faults.common import region_sites, site_outage
from telco.noc.names import PROTECTED, REGIONS
from telco.noc.records import Fix
from telco.noc.timeutil import secs


def plan(ctx: Ctx, protected: bool) -> FaultPlan:
    rng, b, t0 = ctx.rng, ctx.builder, ctx.t0
    idx = rng.choice([i for i in range(len(REGIONS)) if (i in PROTECTED) == protected])
    code = REGIONS[idx][0]
    agg, link = f"AGG-{code}-01", f"LNK-{code}-01"
    cr = ctx.elements[link].ends[1]
    b.add(
        t0,
        agg,
        "LOS",
        f"Loss of signal on uplink interface towards {cr} (link {link})",
        role="required",
    )
    b.add(
        t0 + secs(2),
        cr,
        "LOS",
        f"Loss of signal on interface towards {agg} (link {link})",
        role="support",
    )
    b.add(
        t0 + secs(6),
        agg,
        "ROUTING_PEER_DOWN",
        f"OSPF adjacency to {cr} lost (interface down)",
        role="support",
    )
    sites = region_sites(ctx, code)
    for site in sites:
        site_outage(ctx, site, t0 + secs(10))
    fix = Fix("reroute_traffic", link) if protected else None
    variant = "link_cut_protected" if protected else "link_cut_unprotected"
    return FaultPlan(variant, "link_cut", link, fix, code, sites)
