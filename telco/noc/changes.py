"""The change log (background changes, the planted change if any, one decoy) and the maintenance
calendar."""

from __future__ import annotations

from datetime import timedelta

from telco.noc.faults.base import Ctx, FaultPlan
from telco.noc.names import CHANGE_SUMMARIES, OWNERS, WINDOW_TEXTS
from telco.noc.noise import NoiseInfo
from telco.noc.records import Change, Window
from telco.noc.timeutil import fmt, mins


def _routers(ctx: Ctx) -> list[str]:
    kinds = ("agg_router", "core_router", "core_nf")
    return sorted(e.id for e in ctx.elements.values() if e.kind in kinds)


def _background(ctx: Ctx, count: int) -> list[Change]:
    rng, out = ctx.rng, []
    for _ in range(count):
        target = rng.choice(_routers(ctx))
        start = ctx.t0.replace(hour=2, minute=0, second=0) - timedelta(days=rng.randint(1, 30))
        end = start + mins(rng.randint(10, 90))
        status = "rolled_back" if rng.random() < 0.1 else "applied"
        summary = rng.choice(CHANGE_SUMMARIES).format(t=target)
        out.append(
            Change(
                ctx.change_id(),
                target,
                summary,
                fmt(start),
                fmt(end),
                rng.choice(OWNERS),
                ctx.rollback_id(),
                status,
            )
        )
    return out


def _decoy_target(ctx: Ctx, plan: FaultPlan) -> str:
    """A change that looks suspicious but touches nothing the storm depends on."""
    rng = ctx.rng
    if ctx.level.decoy_gap[0] < 10 and plan.type != "power_failure":  # hard: a site in the storm
        required = {a.element for r in ctx.builder.rows if (a := r.alarm).role == "required"}
        pool = [s for s in plan.affected if s not in required and s != plan.element]
        if pool:
            return rng.choice(sorted(pool))
    other = [r for r in _routers(ctx) if r.startswith("AGG") and plan.region not in r]
    return rng.choice(other)


def _decoy(ctx: Ctx, plan: FaultPlan) -> Change:
    rng, lo_hi = ctx.rng, ctx.level.decoy_gap
    target = _decoy_target(ctx, plan)
    start = ctx.t0 - mins(rng.randint(*lo_hi))
    summary = rng.choice(
        (
            "Parameter audit on {t}",
            "Neighbour list update on {t}",
            "Software baseline alignment on {t}",
        )
    ).format(t=target)
    return Change(
        ctx.change_id(),
        target,
        summary,
        fmt(start),
        fmt(start + mins(6)),
        rng.choice(OWNERS),
        ctx.rollback_id(),
    )


def build_changes(ctx: Ctx, plan: FaultPlan) -> tuple[list[Change], Change]:
    decoy = _decoy(ctx, plan)
    allc = _background(ctx, ctx.level.changes) + plan.changes + [decoy]
    return sorted(allc, key=lambda c: c.start), decoy


def build_windows(ctx: Ctx, plan: FaultPlan, noise: NoiseInfo) -> list[Window]:
    rng, t0, lvl = ctx.rng, ctx.t0, ctx.level
    specs = []
    for _ in range(lvl.windows):
        day = timedelta(days=rng.choice([d for d in range(-14, 15) if d != 0]))
        start = t0.replace(hour=1, minute=0, second=0) + day
        specs.append(
            ((rng.choice(_routers(ctx)),), start, start + mins(180), rng.choice(WINDOW_TEXTS))
        )
    if lvl.flapper_window:
        text = f"Optical module replacement and interface tests on {noise.flapper}; flaps expected"
        specs.append(((noise.flapper,), t0 - mins(60), t0 + mins(120), text))
    if lvl.suppress_window:
        required = {a.element for r in ctx.builder.rows if (a := r.alarm).role == "required"}
        scope = tuple(s for s in sorted(plan.affected) if s not in required)[-2:]
        specs.append(
            (
                scope,
                t0 - mins(30),
                t0 + mins(90),
                "Radio software upgrade batch; alarms suppressed for scope",
            )
        )
    specs.sort(key=lambda s: s[1])
    return [
        Window(f"MW-{n:04d}", sc, fmt(a), fmt(b), d) for n, (sc, a, b, d) in enumerate(specs, 1)
    ]


def apply_maintenance(alarms: list, windows: list[Window]) -> None:
    for alarm in alarms:
        if alarm.role == "required":
            continue
        hit = next(
            (
                w
                for w in windows
                if alarm.element in w.scope and w.start <= alarm.raised_at <= w.end
            ),
            None,
        )
        alarm.maint = hit.id if hit else ""
