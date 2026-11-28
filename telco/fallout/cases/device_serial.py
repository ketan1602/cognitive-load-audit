from __future__ import annotations

from telco.fallout import actors, records
from telco.fallout.cases.garble import garble_serial
from telco.fallout.cases.registry import register
from telco.fallout.cases.spec import CaseSpec, act
from telco.fallout.ctx import Ctx


@register("device_serial_missing")
def build(ctx: Ctx) -> CaseSpec:
    order, dev = ctx.order, ctx.device
    good = dev["serial"]
    order["device_serial"] = garble_serial(ctx.rng, good)
    for _ in range(2):  # shipped to other customers, serials one digit away from the real one
        holder = actors.foreign_order(ctx, "in_progress")["id"]
        near = records.device(ctx.ids, ctx.rng, "shipped", holder, garble_serial(ctx.rng, good))
        ctx.w.inventory[near["id"]] = near
    fix = [
        act("update_order_field", order_id=order["id"], field="device_serial", value=good),
        act("retry_activation", order_id=order["id"], from_step="resource_allocate"),
    ]
    return CaseSpec(
        "device_serial_missing",
        "RESOURCE_ALLOCATE",
        "E4404",
        "-",
        fix,
        [dev["id"]],
        order_fields={"device_serial": good},
    )
