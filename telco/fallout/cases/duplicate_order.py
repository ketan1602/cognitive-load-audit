from __future__ import annotations

from telco.fallout import actors
from telco.fallout.cases.registry import register
from telco.fallout.cases.spec import CaseSpec, act
from telco.fallout.ctx import Ctx


@register("duplicate_order")
def build(ctx: Ctx) -> CaseSpec:
    order = ctx.order
    state = ctx.rng.choice(["in_progress", "completed"])
    first = actors.new_order(ctx, ctx.customer, order["product"], ctx.addr, state, 157)
    first.update(account=order["account"], feature_codes=list(order["feature_codes"]))
    fix = [act("update_order_field", order_id=order["id"], field="duplicate_of", value=first["id"])]
    return CaseSpec(
        "duplicate_order",
        "VALIDATE",
        "E3301",
        "-",
        fix,
        [first["id"]],
        final_state="cancelled",
        order_fields={"duplicate_of": first["id"]},
    )
