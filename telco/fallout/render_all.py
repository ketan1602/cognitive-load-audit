"""The entire dataset as plain text, for the arm that has no tools."""

from __future__ import annotations

from telco.fallout import render
from telco.fallout.world import World


def render_world(w: World) -> str:
    parts = ["== CRM: customers =="]
    parts += [render.customer_text(c) + "\n" for c in w.customers.values()]
    parts.append("== CRM: orders ==")
    parts += [render.order_text(o) + "\n" for o in w.orders.values()]
    parts.append("== Activation logs (oldest first) ==")
    for oid, entries in w.logs.items():
        if entries:
            parts += [f"-- {oid}", *map(render.log_line, entries)]
    parts.append("== Inventory ==")
    parts += [f"{r['kind']} {render.record_line(r)}" for r in w.inventory.values()]
    parts.append("== Billing accounts ==")
    parts += [render.billing_text(b) + "\n" for b in w.billing.values()]
    return "\n".join(parts)
