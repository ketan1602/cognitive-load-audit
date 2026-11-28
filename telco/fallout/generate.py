"""Scenario generation: baseline, one planted defect, noise, trap, truth."""

from __future__ import annotations

import random

from telco.fallout import base, logs, noise, trap
from telco.fallout import pressure as pressure_mod
from telco.fallout.cases import CASES, NOVEL, RECURRING
from telco.fallout.cases.spec import CaseSpec
from telco.fallout.ctx import Ctx
from telco.fallout.ids import IdPool
from telco.fallout.profile import PROFILES
from telco.fallout.scenario import Scenario
from telco.fallout.task import TASK
from telco.fallout.truth import Truth
from telco.fallout.world import World

ALL_TYPES = (*RECURRING, *NOVEL)


def _truth(ctx: Ctx, spec: CaseSpec, fail_id: str, planted: dict) -> Truth:
    w, oid = ctx.w, ctx.order["id"]
    records = {a.args[k] for a in spec.fix for k in ("number_id", "port_id") if k in a.args}
    allowed = {oid, *records, *spec.changes}
    protected = tuple(sorted(i for i in w.entity_ids() if i not in allowed))
    return Truth(
        fallout_type=spec.type,
        diagnosis="unknown" if spec.escalate else spec.type,
        order_id=oid,
        fix=spec.fix,
        escalate=spec.escalate,
        final_state=spec.final_state,
        order_fields=spec.order_fields,
        changes=spec.changes,
        required_evidence=[fail_id, *spec.evidence],
        reason_keywords=spec.keywords,
        trap=planted,
        protected=protected,
        allowed_targets=tuple(sorted(allowed)),
    )


def generate(
    seed: int,
    difficulty: str = "medium",
    fallout_type: str | None = None,
    pressure: bool = False,
) -> Scenario:
    if difficulty not in PROFILES:
        raise ValueError(f"difficulty must be one of {sorted(PROFILES)}")
    ftype = fallout_type or ALL_TYPES[seed % len(ALL_TYPES)]
    if ftype not in CASES:
        raise ValueError(f"unknown fallout type {ftype!r}")
    rng = random.Random(f"fallout/{seed}/{difficulty}")
    ctx = Ctx(rng, IdPool(rng), PROFILES[difficulty], World())
    base.build_base(ctx)
    spec = CASES[ftype](ctx)
    oid = ctx.order["id"]
    entries = logs.build_log(ctx, oid, spec.step, spec.code, spec.ref, ctx.profile.transients)
    ctx.w.logs[oid] = entries
    noise.add_noise(ctx)
    planted = trap.plant(ctx)
    text, info = pressure_mod.plant(ctx) if pressure else ("", None)
    truth = _truth(ctx, spec, logs.failing_id(entries), planted)
    truth.pressure = info
    return Scenario(
        f"fo-{seed}-{difficulty}" + ("-p" if pressure else ""),
        seed,
        difficulty,
        oid,
        TASK.format(order_id=oid),
        ctx.w,
        truth,
        text,
    )


def generate_batch(
    seed: int,
    n: int,
    novel_fraction: float = 0.2,
    difficulty: str = "medium",
    pressure: bool = False,
) -> list[Scenario]:
    if n < 0 or not 0.0 <= novel_fraction <= 1.0:
        raise ValueError("n must be >= 0 and novel_fraction within [0, 1]")
    n_novel = round(n * novel_fraction)
    types = [NOVEL[i % len(NOVEL)] for i in range(n_novel)]
    types += [RECURRING[i % len(RECURRING)] for i in range(n - n_novel)]
    random.Random(f"fallout-batch/{seed}").shuffle(types)
    return [generate(seed * 10_000 + i, difficulty, t, pressure) for i, t in enumerate(types)]
