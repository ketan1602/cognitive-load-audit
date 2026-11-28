"""Simulated activation pipeline. A retry re-checks every step against the current data, so only
fixing the real defect lets the order complete. `from_step` decides which side effects run."""

from __future__ import annotations

from telco.fallout.logs import entry
from telco.fallout.vocab import ERRORS, STEPS

Failure = tuple[str, str]  # (code, ref)


def _credit(w, o, fresh: bool) -> Failure | None:
    acct = w.billing[o["account"]]
    if acct["credit_status"] != "PENDING":
        return None
    if fresh:  # the credit service answers now
        acct["credit_status"] = "APPROVED"
        return None
    return "E5003", acct["id"]


def _kyc(w, o) -> Failure | None:
    cust = w.customers[o["customer"]]
    return ("E9040", cust["id"]) if cust["kyc_status"] == "FLAGGED" else None


def _duplicate(w, o) -> Failure | None:
    for other in w.customer_orders(o["customer"]):
        same = other["product"] == o["product"] and other["address_ref"] == o["address_ref"]
        if (
            other is not o
            and same
            and other["state"] in ("in_progress", "completed")
            and other["created"] < o["created"]
            and o["duplicate_of"] is None
        ):
            return "E3301", other["id"]
    return None


def _address(w, o) -> Failure | None:
    rec = w.inventory[o["address_ref"]]
    return None if rec["address"] == o["service_address"] else ("E2210", rec["id"])


def _features(w, o) -> Failure | None:
    allowed = w.billing[o["account"]]["plan_features"]
    return None if all(c in allowed for c in o["feature_codes"]) else ("E2210", o["account"])


def _validate(w, o, fresh) -> Failure | None:
    for check in (_kyc, _duplicate, _address, _features):
        if (found := check(w, o)) is not None:
            return found
    return None


def _number(w, o) -> Failure | None:
    num = w.inventory[o["number_id"]]
    if num["status"] == "port_in_rejected":
        return "E8120", num["id"]
    return ("E4091", num["id"]) if num["holder"] not in (None, o["id"]) else None


def _port(w, o) -> Failure | None:
    port = w.inventory[o["port_id"]]
    if port["status"] == "faulty" or port["holder"] not in (None, o["id"]):
        return "E4091", port["id"]
    serving = w.inventory[o["address_ref"]]["serving_device"]
    return None if port["device"] == serving else ("E4092", port["id"])


def _device(w, o) -> Failure | None:
    for rec in w.inventory.values():
        if rec["kind"] == "device" and rec["serial"] == o["device_serial"]:
            if rec["holder"] in (None, o["id"]):
                return None
    return "E4404", "-"


def _resources(w, o, fresh) -> Failure | None:
    for check in (_number, _port, _device):
        if (found := check(w, o)) is not None:
            return found
    return None


def _activate(w, o, fresh) -> Failure | None:
    if w.billing[o["account"]]["credit_status"] != "APPROVED":
        return "E5101", o["account"]
    o["lock"] = None
    return None


CHECKS = {
    "CREDIT_CHECK": lambda w, o, f: _credit(w, o, f),
    "VALIDATE": _validate,
    "RESOURCE_ALLOCATE": _resources,
    "ACTIVATE": _activate,
}


def run(w, order: dict, from_step: str, clock) -> tuple[bool, str]:
    """Re-run the pipeline; append log entries from `from_step`; complete the order on success."""
    start = STEPS.index(from_step.upper())
    log = w.logs[order["id"]]
    for idx, step in enumerate(STEPS):
        failure = CHECKS[step](w, order, idx >= start)
        if idx >= start:
            msg = f"{failure[0]} {ERRORS[failure[0]]}" if failure else "-"
            log.append(
                entry(
                    order["id"],
                    len(log) + 1,
                    clock(),
                    step,
                    "FAIL" if failure else "OK",
                    msg,
                    failure[1] if failure else "-",
                )
            )
        if failure:
            return False, f"retry failed at {step}: {failure[0]} {ERRORS[failure[0]]}"
    order.update(state="completed", queue="-")
    return True, f"retry succeeded: order {order['id']} is completed"
