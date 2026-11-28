"""Power fault: a mains feed fails; the sites it serves run on battery, then go dark."""

from __future__ import annotations

from telco.noc.faults.base import Ctx, FaultPlan
from telco.noc.faults.common import site_outage
from telco.noc.timeutil import mins, secs


def plan(ctx: Ctx) -> FaultPlan:
    rng, b, t0 = ctx.rng, ctx.builder, ctx.t0
    feeds = sorted(e.id for e in ctx.elements.values() if e.kind == "power_feed")
    feed = rng.choice(feeds)
    sites = sorted(e.id for e in ctx.elements.values() if feed in e.depends_on)
    first = []
    for site in sites:
        t = t0 + secs(rng.randint(0, 40))
        autonomy = rng.randint(24, 34)
        text = (
            f"AC mains failure on feed {feed}; rectifier on battery, autonomy about {autonomy} min"
        )
        first.append((t, b.add(t, site, "MAINS_FAIL", text, role="support")))
        low = f"Battery at 20 percent; site will shut down in about 10 min (feed {feed})"
        b.add(t + mins(autonomy - 10), site, "BATTERY_LOW", low)
        site_outage(ctx, site, t + mins(autonomy))
    for _, alarm in sorted(first, key=lambda p: p[0])[:2]:
        alarm.role = "required"
    return FaultPlan("power_failure", "power_failure", feed, None, feed.split("-")[1], sites)
