from __future__ import annotations

from telco.fallout.cases.garble import garble_address
from telco.fallout.cases.registry import register
from telco.fallout.cases.spec import CaseSpec, act
from telco.fallout.ctx import Ctx


@register("address_mismatch")
def build(ctx: Ctx) -> CaseSpec:
    order, good = ctx.order, ctx.addr["address"]
    order["service_address"] = garble_address(ctx.rng, good)
    fix = [
        act("update_order_field", order_id=order["id"], field="service_address", value=good),
        act("retry_activation", order_id=order["id"], from_step="validate"),
    ]
    return CaseSpec(
        "address_mismatch",
        "VALIDATE",
        "E2210",
        "-",
        fix,
        [ctx.addr["id"]],
        order_fields={"service_address": good},
    )
