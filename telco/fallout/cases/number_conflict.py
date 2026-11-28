from __future__ import annotations

from telco.fallout import actors
from telco.fallout.cases.registry import register
from telco.fallout.cases.spec import CaseSpec, act
from telco.fallout.clock import day
from telco.fallout.ctx import Ctx


@register("number_reservation_conflict")
def build(ctx: Ctx) -> CaseSpec:
    holder = actors.foreign_order(ctx, "cancelled")
    num, order = ctx.number, ctx.order
    num.update(holder=holder["id"], reserved_until=day(-2))
    fix = [
        act("release_number", number_id=num["id"]),
        act("retry_activation", order_id=order["id"], from_step="resource_allocate"),
    ]
    return CaseSpec(
        "number_reservation_conflict",
        "RESOURCE_ALLOCATE",
        "E4091",
        "-",
        fix,
        [num["id"], holder["id"]],
        changes={num["id"]: {"status": "available", "holder": None}},
    )
