"""Core fault: a user-plane function runs out of sessions. A leak is fixed by moving traffic to the
healthy peer; an exhausted licence is not something the available actions can fix."""

from __future__ import annotations

from telco.noc.faults.base import Ctx, FaultPlan
from telco.noc.graph import dependent_sites
from telco.noc.records import Fix
from telco.noc.timeutil import mins, secs

LEAK = "Session table full (100 percent); memory utilisation 97 percent and rising, uptime 41 days"
LICENCE = "Licensed session capacity reached (2.4M sessions); new sessions are rejected"


def plan(ctx: Ctx, licence: bool) -> FaultPlan:
    rng, b, t0 = ctx.rng, ctx.builder, ctx.t0
    upf = rng.choice(("CORE-UPF-01", "CORE-UPF-02"))
    peer = "CORE-UPF-02" if upf == "CORE-UPF-01" else "CORE-UPF-01"
    kind = "LICENCE_EXHAUSTED" if licence else "CAPACITY_EXHAUSTED"
    b.add(
        t0 - mins(30), upf, "CAPACITY_THRESHOLD", "Session capacity at 80 percent", role="support"
    )
    b.add(
        t0 - mins(12),
        upf,
        "CAPACITY_THRESHOLD",
        "Session capacity at 92 percent",
        severity="major",
        role="support",
    )
    b.add(t0, upf, kind, LICENCE if licence else LEAK, role="required")
    sites = dependent_sites(ctx.elements, upf)
    for site in sites:
        t = t0 + secs(rng.randint(20, 240))
        b.add(t, site, "SESSION_SETUP_FAIL", f"Session setup rejected by {upf} (cause: congestion)")
        for _ in range(rng.randint(1, 2)):
            text = f"Data session setup success rate {rng.randint(30, 70)} percent (threshold 98)"
            b.add(t + mins(rng.randint(3, 10)), site, "KPI_DEGRADED", text)
    fix = None if licence else Fix("reroute_traffic", upf)
    variant = "licence_exhaustion" if licence else "capacity_leak"
    return FaultPlan(variant, "capacity_exhaustion", upf, fix, "CORE", sites, decoys=[peer])
