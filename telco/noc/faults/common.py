"""Alarm patterns shared by several faults."""

from __future__ import annotations

from datetime import datetime

from telco.noc.faults.base import Ctx
from telco.noc.timeutil import mins, secs


def region_sites(ctx: Ctx, code: str) -> list[str]:
    return sorted(e.id for e in ctx.elements.values() if e.kind == "site" and e.region == code)


def site_outage(ctx: Ctx, site: str, start: datetime) -> None:
    """A site that lost its backhaul or power: unreachable, cells down, KPIs collapsing."""
    rng, b = ctx.rng, ctx.builder
    t = start + secs(rng.randint(10, 90))
    b.add(t, site, "SITE_UNREACHABLE", "NMS heartbeat lost; 5 consecutive probes failed")
    for k in (1, 2, 3):
        text = f"Cell {site[-7:]}-{k} out of service (S1 link failure)"
        b.add(t + secs(rng.randint(3, 40)), site, "CELL_DOWN", text)
    b.add(t + secs(20), site, "S1_LINK_DOWN", "S1 association to core lost")
    for _ in range(2):
        text = f"RRC setup success rate {rng.randint(8, 48)} percent (threshold 95)"
        b.add(t + mins(rng.randint(4, 12)), site, "KPI_DEGRADED", text)
