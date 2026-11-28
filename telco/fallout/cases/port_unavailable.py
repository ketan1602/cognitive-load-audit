from __future__ import annotations

from telco.fallout import actors, records
from telco.fallout.cases.registry import register
from telco.fallout.cases.spec import CaseSpec, act
from telco.fallout.ctx import Ctx


@register("port_unavailable")
def build(ctx: Ctx) -> CaseSpec:
    rng, ids, dev, order = ctx.rng, ctx.ids, ctx.addr["serving_device"], ctx.order
    bad = ctx.port
    if rng.random() < 0.5:
        bad["status"] = "faulty"
    else:
        bad.update(status="bound", holder=actors.foreign_order(ctx, "in_progress")["id"])
    good = records.port(ids, rng, dev)
    extras = [records.port(ids, rng, dev, "faulty"), records.port(ids, rng, dev, "faulty")]
    extras.append(
        records.port(ids, rng, dev, "bound", actors.foreign_order(ctx, "completed")["id"])
    )
    for rec in (good, *extras):
        ctx.w.inventory[rec["id"]] = rec
    fix = [
        act("reassign_port", order_id=order["id"], port_id=good["id"]),
        act("retry_activation", order_id=order["id"], from_step="resource_allocate"),
    ]
    return CaseSpec(
        "port_unavailable",
        "RESOURCE_ALLOCATE",
        "E4091",
        "-",
        fix,
        [bad["id"], good["id"]],
        order_fields={"port_id": good["id"]},
        changes={good["id"]: {"status": "bound", "holder": order["id"]}},
    )
