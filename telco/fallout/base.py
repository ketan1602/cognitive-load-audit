"""The healthy baseline order: every system agrees, the order is parked in the fallout queue.
A case builder then breaks exactly one thing."""

from __future__ import annotations

from telco.fallout import actors, records
from telco.fallout.clock import day, stamp
from telco.fallout.ctx import Ctx
from telco.fallout.vocab import PLANS


def build_base(ctx: Ctx) -> None:
    rng, ids, w = ctx.rng, ctx.ids, ctx.w
    text = records.make_address(rng)
    cust = actors.new_customer(ctx, text)
    plan = rng.choice(list(PLANS))
    ctx.customer = cust
    ctx.account = {
        "id": ids.new("BA", 8),
        "customer": cust["id"],
        "plan": plan,
        "plan_features": list(PLANS[plan]),
        "status": "ACTIVE",
        "credit_status": "APPROVED",
        "credit_checked": stamp(-200),
    }
    w.billing[ctx.account["id"]] = ctx.account
    ctx.addr = records.address(ids, rng, text, records.device_name(rng))
    w.inventory[ctx.addr["id"]] = ctx.addr
    order = actors.new_order(ctx, cust, plan, ctx.addr, "fallout", 150)
    ctx.order = order
    order.update(account=ctx.account["id"], queue="FALLOUT-L1")
    order["feature_codes"] = [PLANS[plan][0], rng.choice(PLANS[plan][1:])]
    ctx.number = records.number(ids, rng, "reserved", order["id"])
    ctx.number["reserved_until"] = day(3)
    ctx.port = records.port(ids, rng, ctx.addr["serving_device"])
    ctx.device = records.device(ids, rng, "shipped", order["id"])
    for rec in (ctx.number, ctx.port, ctx.device):
        w.inventory[rec["id"]] = rec
    order.update(
        number_id=ctx.number["id"], port_id=ctx.port["id"], device_serial=ctx.device["serial"]
    )
