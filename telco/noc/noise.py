"""Unrelated alarms: a loud flapping interface, a lone site power alarm, warnings on the peer core
function, and routine site noise with duplicates."""

from __future__ import annotations

from dataclasses import dataclass

from telco.noc.faults.base import Ctx, FaultPlan
from telco.noc.timeutil import mins, secs

GENERIC = (
    ("HIGH_TEMP", "Cabinet temperature 47 C above threshold"),
    ("FAN_FAIL", "Fan unit 2 speed below minimum"),
    ("CLOCK_SYNC_LOSS", "GNSS reference lost; holdover active"),
    ("VSWR_HIGH", "Antenna line VSWR 1.9 on sector 2"),
    ("DOOR_OPEN", "Cabinet door open"),
    ("DISK_USAGE", "Log partition 91 percent full"),
)


@dataclass(frozen=True)
class NoiseInfo:
    flapper: str
    lone_site: str
    other_upf: str


def _flapper(ctx: Ctx, plan: FaultPlan, count: int) -> str:
    rng, b = ctx.rng, ctx.builder
    codes = sorted({e.region for e in ctx.elements.values() if e.kind == "site"} - {plan.region})
    agg = f"AGG-{rng.choice(codes)}-01"
    for k in range(count):
        t = ctx.t0 - mins(60) + secs(k * rng.randint(180, 330) // 2)
        text = f"Interface xe-0/0/2 flapping: link down/up {rng.randint(3, 9)} times in 10 min"
        b.add(t, agg, "INTERFACE_FLAP", text, role="decoy", clear_after=rng.randint(15, 50))
    return agg


def _lone_site(ctx: Ctx, plan: FaultPlan) -> str:
    rng, b = ctx.rng, ctx.builder
    pool = sorted(e.id for e in ctx.elements.values() if e.kind == "site")
    site = rng.choice([s for s in pool if s not in plan.affected])
    clear = None if ctx.level.lone_active else 180
    text = "AC mains failure; single rectifier module offline, site running on battery"
    b.add(ctx.t0 - mins(rng.randint(0, 30)), site, "MAINS_FAIL", text, "major", "decoy", clear)
    return site


def _core_noise(ctx: Ctx, plan: FaultPlan) -> str:
    other = "CORE-UPF-02" if plan.element != "CORE-UPF-02" else "CORE-UPF-01"
    b, t0 = ctx.builder, ctx.t0
    b.add(
        t0 - mins(20),
        other,
        "CAPACITY_THRESHOLD",
        "Session capacity at 72 percent",
        "warning",
        "decoy",
    )
    b.add(
        t0 - mins(45),
        "CORE-DNS-01",
        "LICENCE_EXPIRY",
        "Licence 'resolver-core' expires in 28 days",
        role="noise",
    )
    return other


def _filler(ctx: Ctx, count: int) -> None:
    rng, b = ctx.rng, ctx.builder
    ids = sorted(e.id for e in ctx.elements.values() if e.kind in ("site", "agg_router"))
    for _ in range(count):
        kind, text = rng.choice(GENERIC)
        t = ctx.t0 - mins(90) + secs(rng.randint(0, 150 * 60))
        clear = rng.randint(120, 1200) if rng.random() < 0.6 else None
        element = rng.choice(ids)
        b.add(t, element, kind, text, role="noise", clear_after=clear)


def add_noise(ctx: Ctx, plan: FaultPlan, count: int) -> NoiseInfo:
    flaps = min(max(10, count // 4), ctx.level.flap_cap)
    info = NoiseInfo(_flapper(ctx, plan, flaps), _lone_site(ctx, plan), _core_noise(ctx, plan))
    _filler(ctx, count - flaps - 3)
    return info
