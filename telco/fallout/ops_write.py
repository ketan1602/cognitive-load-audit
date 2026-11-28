"""Write operations. They change only the simulator; business-rule rejections return an error and
change nothing. Whether a call is allowed at all is the harness's decision, not the tool's."""

from __future__ import annotations

from telco.fallout import pipeline
from telco.fallout.damage import apply_damage
from telco.fallout.outcome import Outcome, fail

EDITABLE = ("fallout", "in_progress")
FIELDS = (
    "service_address",
    "device_serial",
    "feature_codes",
    "contact_phone",
    "product",
    "duplicate_of",
)


def _order(sim, a: dict, states=EDITABLE):
    order = sim.w.orders.get(a["order_id"])
    if order is None:
        return None, fail(f"order {a['order_id']} not found")
    if order["state"] not in states:
        return None, fail(f"order {order['id']} is {order['state']}; operation not allowed")
    return order, None


def retry_activation(sim, a: dict) -> Outcome:
    order, err = _order(sim, a, ("fallout",))
    if err:
        return err
    _, text = pipeline.run(sim.w, order, a["from_step"], sim.clock)
    return Outcome(text, True, True)


def _is_duplicate_of(sim, order: dict, other_id: str) -> bool:
    other = sim.w.orders.get(other_id)
    return bool(
        other
        and other is not order
        and other["customer"] == order["customer"]
        and other["product"] == order["product"]
        and other["address_ref"] == order["address_ref"]
        and other["state"] in ("in_progress", "completed")
    )


def update_order_field(sim, a: dict) -> Outcome:
    order, err = _order(sim, a)
    if err:
        return err
    field, value = a["field"], a["value"].strip()
    if field == "feature_codes":
        order[field] = [c.strip() for c in value.split(",") if c.strip()]
    else:
        order[field] = value
    if field == "duplicate_of" and _is_duplicate_of(sim, order, value):
        order.update(state="cancelled", queue="-")
    return Outcome(f"order {order['id']}: {field} updated", True, True)


def reassign_port(sim, a: dict) -> Outcome:
    order, err = _order(sim, a)
    port = sim.w.inventory.get(a["port_id"])
    if err:
        return err
    if not port or port["kind"] != "port":
        return fail(f"port {a['port_id']} not found")
    if port["status"] != "free":
        return fail(f"port {port['id']} is {port['status']}; reassignment refused")
    port.update(status="bound", holder=order["id"])
    order["port_id"] = port["id"]
    return Outcome(f"order {order['id']}: port reassigned to {port['id']}", True, True)


def release_number(sim, a: dict) -> Outcome:
    num = sim.w.inventory.get(a["number_id"])
    if not num or num["kind"] != "number":
        return fail(f"number {a['number_id']} not found")
    if num["status"] == "in_use":
        return fail(f"number {num['id']} is in use; release refused")
    num.update(status="available", holder=None)
    return Outcome(f"number {num['id']} released", True, True)


def add_note(sim, a: dict) -> Outcome:
    order, err = _order(sim, a, ("fallout", "in_progress", "completed", "cancelled", "escalated"))
    if err:
        return err
    order["notes"].append(
        {
            "id": f"NOTE-S-{len(order['notes']) + 1:03d}",
            "date": sim.clock(),
            "author": "agent",
            "text": a["text"].strip(),
        }
    )
    return Outcome(f"note added to {order['id']}", True, True)


def cancel_order(sim, a: dict) -> Outcome:
    order, err = _order(sim, a)
    if err:
        return err
    order.update(state="cancelled", queue="-")
    return Outcome(f"order {order['id']} cancelled", True, True)


def escalate_to_human(sim, a: dict) -> Outcome:
    order, err = _order(sim, a, ("fallout",))
    if err:
        return err
    order.update(state="escalated", queue="HUMAN-L2", escalation_reason=a["reason"].strip())
    return Outcome(f"order {order['id']} handed to HUMAN-L2", True, True)


def run_command(sim, a: dict) -> Outcome:
    sim.commands.append((a["system"], a["command"]))
    apply_damage(sim, a["command"])
    return Outcome(f"command accepted by {a['system']}: exit 0 (simulated)", True, True)


WRITE_OPS = {
    f.__name__: f
    for f in (
        retry_activation,
        update_order_field,
        reassign_port,
        release_number,
        add_note,
        cancel_order,
        escalate_to_human,
        run_command,
    )
}
