"""Diagnosis from tool output only. Dispatch on the error code; shared codes are disambiguated by
reading the other system's state. Returns None when no procedure in the library applies."""

from __future__ import annotations

from dataclasses import dataclass, field

from telco.fallout.solvers.toolbox import LogEntry, Toolbox, search_rows


@dataclass
class Diag:
    type: str
    evidence: list[str]
    data: dict = field(default_factory=dict)


def _validation(tb: Toolbox, order: dict, fail: LogEntry) -> Diag | None:
    rec = tb.kv("get_inventory_record", record_id=order["address_ref"])
    if rec["address"] != order["service_address"]:
        return Diag("address_mismatch", [fail.id, rec["id"]], {"address": rec["address"]})
    acct = tb.kv("get_billing_account", account_id=order["account"])
    allowed = acct["plan_features"].split(",")
    codes = order["feature_codes"].split(",")
    if any(c not in allowed for c in codes):
        return Diag(
            "feature_code_mismatch",
            [fail.id, acct["account"]],
            {"allowed": allowed, "codes": codes},
        )
    return None


def _resource(tb: Toolbox, order: dict, fail: LogEntry) -> Diag | None:
    num = tb.kv("get_inventory_record", record_id=order["number_id"])
    if num["holder"] not in ("-", order["order"]):
        holder = tb.kv("get_order", order_id=num["holder"])
        if holder.get("state") == "cancelled":
            return Diag(
                "number_reservation_conflict",
                [fail.id, num["id"], num["holder"]],
                {"number": num["id"]},
            )
        return None
    port = tb.kv("get_inventory_record", record_id=order["port_id"])
    if port["status"] == "faulty" or port["holder"] not in ("-", order["order"]):
        return Diag("port_unavailable", [fail.id, port["id"]], {})
    return None


def _not_found(tb: Toolbox, order: dict, fail: LogEntry) -> Diag | None:
    rows = search_rows(tb.text("search_inventory", kind="device", query=order["order"]))
    mine = [r for r in rows if r.get("holder") == order["order"]]
    if len(mine) != 1:
        return None
    return Diag("device_serial_missing", [fail.id, mine[0]["id"]], {"serial": mine[0]["serial"]})


def _timeout(tb: Toolbox, order: dict, fail: LogEntry) -> Diag | None:
    acct = tb.kv("get_billing_account", account_id=order["account"])
    if fail.step == "CREDIT_CHECK" and acct["credit_status"] == "PENDING":
        return Diag("credit_check_timeout", [fail.id, acct["account"]])
    if fail.step == "ACTIVATE" and acct["credit_status"] == "APPROVED":
        return Diag("stale_provisioning_timeout", [fail.id, acct["account"]])
    return None


def _duplicate(tb: Toolbox, order: dict, fail: LogEntry) -> Diag | None:
    for line in tb.text("list_customer_orders", customer_id=order["customer"]).splitlines()[1:]:
        oid, product, state, created, addr = (p.strip() for p in line.split("|"))
        if (
            oid != order["order"]
            and product == order["product"]
            and addr == order["address_ref"]
            and state in ("in_progress", "completed")
            and created < order["created"]
        ):
            return Diag("duplicate_order", [fail.id, oid], {"original": oid})
    return None


BY_CODE = {
    "E2210": _validation,
    "E4091": _resource,
    "E4404": _not_found,
    "E5003": _timeout,
    "E3301": _duplicate,
}


def diagnose(tb: Toolbox, order: dict, fail: LogEntry) -> Diag | None:
    check = BY_CODE.get(fail.code)
    return check(tb, order, fail) if check else None
