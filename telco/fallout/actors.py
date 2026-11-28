"""Customers and orders (the CRM side of the world)."""

from __future__ import annotations

from telco.fallout import records
from telco.fallout.clock import stamp
from telco.fallout.ctx import Ctx
from telco.fallout.vocab import FIRST, LAST

CORE_FIELDS = (
    "customer",
    "account",
    "product",
    "service_address",
    "address_ref",
    "number_id",
    "port_id",
    "device_serial",
    "feature_codes",
    "contact_phone",
    "duplicate_of",
)


def new_customer(ctx: Ctx, address: str) -> dict:
    rng = ctx.rng
    cid = ctx.ids.new("CUS", 6)
    name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
    cust = {
        "id": cid,
        "name": name,
        "address": address,
        "phone": f"+99 {rng.randrange(100, 999)} {rng.randrange(100000, 999999)}",
        "segment": rng.choice(["residential", "business"]),
        "kyc_status": "VERIFIED",
        "kyc_detail": "-",
        "notes": [],
    }
    ctx.w.customers[cid] = cust
    return cust


def new_order(ctx: Ctx, customer: dict, product: str, addr: dict, state: str, age_min: int) -> dict:
    oid = ctx.ids.new("ORD", 7)
    order = {
        "id": oid,
        "customer": customer["id"],
        "account": None,
        "product": product,
        "service_address": addr["address"],
        "address_ref": addr["id"],
        "number_id": None,
        "port_id": None,
        "device_serial": None,
        "feature_codes": [],
        "contact_phone": customer["phone"],
        "duplicate_of": None,
        "state": state,
        "queue": "-",
        "lock": None,
        "created": stamp(-age_min),
        "notes": [],
        "escalation_reason": None,
    }
    ctx.w.orders[oid] = order
    ctx.w.logs[oid] = []
    return order


def foreign_order(ctx: Ctx, state: str) -> dict:
    """An order of some unrelated customer, used as holder of other people's resources."""
    rng = ctx.rng
    addr_text = records.make_address(rng)
    cust = new_customer(ctx, addr_text)
    addr = records.address(ctx.ids, rng, addr_text, records.device_name(rng))
    ctx.w.inventory[addr["id"]] = addr
    order = new_order(
        ctx, cust, rng.choice(["FBR-100", "FBR-300"]), addr, state, rng.randrange(300, 9000)
    )
    ctx.foreign.append(order)
    return order
