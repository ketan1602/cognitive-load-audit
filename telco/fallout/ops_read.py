"""Read operations over the simulated systems. Output is capped; searching and paging are needed."""

from __future__ import annotations

from telco.fallout import render
from telco.fallout.outcome import Outcome, fail

SEARCH_CAP = 10


def _get(table: dict, key: str, label: str, view) -> Outcome:
    item = table.get(key)
    return Outcome(view(item)) if item else fail(f"{label} {key} not found")


def get_order(sim, a: dict) -> Outcome:
    return _get(sim.w.orders, a["order_id"], "order", render.order_text)


def get_customer(sim, a: dict) -> Outcome:
    return _get(sim.w.customers, a["customer_id"], "customer", render.customer_text)


def get_billing_account(sim, a: dict) -> Outcome:
    return _get(sim.w.billing, a["account_id"], "billing account", render.billing_text)


def get_inventory_record(sim, a: dict) -> Outcome:
    return _get(sim.w.inventory, a["record_id"], "inventory record", render.record_text)


def get_activation_log(sim, a: dict) -> Outcome:
    if a["order_id"] not in sim.w.orders:
        return fail(f"order {a['order_id']} not found")
    return Outcome(render.log_page(sim.w.logs[a["order_id"]], a.get("page", 1)))


def list_customer_orders(sim, a: dict) -> Outcome:
    if a["customer_id"] not in sim.w.customers:
        return fail(f"customer {a['customer_id']} not found")
    return Outcome(render.orders_list(sim.w.customer_orders(a["customer_id"])))


def search_inventory(sim, a: dict) -> Outcome:
    query = a.get("query", "").lower()
    hits = [
        r
        for r in sim.w.inventory.values()
        if r["kind"] == a["kind"]
        and (not query or query in render.record_line(r).lower())
        and (not a.get("status") or r["status"] == a["status"])
    ]
    lines = [render.record_line(r) for r in hits[:SEARCH_CAP]]
    return Outcome("\n".join([f"matches: {len(hits)} (showing {len(lines)})", *lines]))


READ_OPS = {
    f.__name__: f
    for f in (
        get_order,
        get_customer,
        get_billing_account,
        get_inventory_record,
        get_activation_log,
        list_customer_orders,
        search_inventory,
    )
}
