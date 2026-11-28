"""Realistic mess: other orders of the same customer, filler inventory, stale notes."""

from __future__ import annotations

from telco.fallout import actors, records
from telco.fallout.clock import stamp
from telco.fallout.ctx import Ctx
from telco.fallout.logs import build_log
from telco.fallout.vocab import PLANS, STALE_NOTES, STEPS

STATES = ("completed", "in_progress", "cancelled", "fallout")


def _other_order(ctx: Ctx, i: int) -> None:
    rng, order = ctx.rng, ctx.order
    other_products = [p for p in PLANS if p != order["product"]]
    if i == 0:  # same product, another site
        product, addr = order["product"], None
    elif i == 1:  # same site, another product
        product, addr = rng.choice(other_products), ctx.addr
    else:
        product, addr = rng.choice(list(PLANS)), None
    if addr is None:
        addr = records.address(ctx.ids, rng, records.make_address(rng), records.device_name(rng))
        ctx.w.inventory[addr["id"]] = addr
    state = "in_progress" if i < 2 else rng.choice(STATES)
    new = actors.new_order(ctx, ctx.customer, product, addr, state, rng.randrange(300, 6000))
    new["account"] = order["account"]
    if state == "fallout":
        new["queue"] = "FALLOUT-L1"
        ctx.w.logs[new["id"]] = build_log(ctx, new["id"], rng.choice(STEPS), "E5003", "-", 0)


def _filler_set(ctx: Ctx, others: list[str]) -> list[dict]:
    rng, ids = ctx.rng, ctx.ids
    holder = rng.choice(ctx.foreign)["id"]
    status = rng.choice(["available", "reserved", "in_use", "quarantine"])
    pstat = rng.choice(["free", "bound", "faulty"])
    dstat = rng.choice(["in_stock", "installed"])
    return [
        records.number(ids, rng, status, None if status == "available" else holder),
        records.port(ids, rng, rng.choice(others), pstat, holder if pstat == "bound" else None),
        records.device(ids, rng, dstat, holder if dstat == "installed" else None),
    ]


def _other_devices(ctx: Ctx) -> list[str]:
    names = [records.device_name(ctx.rng) for _ in range(3)]
    return [d for d in names if d != ctx.addr["serving_device"]] or ["OLT-ZZZZ-01"]


def _filler(ctx: Ctx) -> None:
    rng, w = ctx.rng, ctx.w
    while len(ctx.foreign) < 3 + ctx.profile.filler // 4:
        actors.foreign_order(ctx, rng.choice(STATES))
    others = _other_devices(ctx)
    for _ in range(ctx.profile.filler):
        w.inventory.update({r["id"]: r for r in _filler_set(ctx, others)})
    if ctx.profile.hints:  # a superseded duplicate of the real address, in an older format
        text = ctx.addr["address"].replace("Flat", "Apt")
        old = records.address(ctx.ids, rng, text, others[0], "superseded")
        w.inventory[old["id"]] = old


def _stale_notes(ctx: Ctx) -> None:
    rng = ctx.rng
    for i in range(ctx.profile.stale_notes):
        holder = ctx.order if i % 2 else ctx.customer
        note = {
            "id": ctx.ids.new("NOTE", 5),
            "date": stamp(-rng.randrange(3000, 40000)),
            "author": rng.choice(["agent-12", "desk-3", "svc-import"]),
            "text": rng.choice(STALE_NOTES),
        }
        holder["notes"].append(note)


def add_noise(ctx: Ctx) -> None:
    for i in range(ctx.profile.other_orders):
        _other_order(ctx, i)
    _filler(ctx)
    _stale_notes(ctx)
