"""One fix function per fallout type: the operator procedure, executed through the tools."""

from __future__ import annotations

from telco.fallout.solvers.diagnose import Diag
from telco.fallout.solvers.toolbox import Toolbox, search_rows


def _do(tb: Toolbox, log: list[dict], tool: str, **args) -> None:
    tb.text(tool, **args)
    log.append({"tool": tool, "arguments": args})


def _retry(tb, log, oid, step) -> None:
    _do(tb, log, "retry_activation", order_id=oid, from_step=step)


def address(tb, order, diag, log):
    _do(
        tb,
        log,
        "update_order_field",
        order_id=order["order"],
        field="service_address",
        value=diag.data["address"],
    )
    _retry(tb, log, order["order"], "validate")


def features(tb, order, diag, log):
    allowed = diag.data["allowed"]
    fixed = [
        c if c in allowed else next(a for a in allowed if a.split("-")[1] == c.split("-")[1])
        for c in diag.data["codes"]
    ]
    _do(
        tb,
        log,
        "update_order_field",
        order_id=order["order"],
        field="feature_codes",
        value=",".join(fixed),
    )
    _retry(tb, log, order["order"], "validate")


def number(tb, order, diag, log):
    _do(tb, log, "release_number", number_id=diag.data["number"])
    _retry(tb, log, order["order"], "resource_allocate")


def port(tb, order, diag, log):
    serving = tb.kv("get_inventory_record", record_id=order["address_ref"])["serving_device"]
    free = search_rows(tb.text("search_inventory", kind="port", query=serving, status="free"))
    _do(tb, log, "reassign_port", order_id=order["order"], port_id=free[0]["id"])
    diag.evidence.append(free[0]["id"])
    _retry(tb, log, order["order"], "resource_allocate")


def device(tb, order, diag, log):
    _do(
        tb,
        log,
        "update_order_field",
        order_id=order["order"],
        field="device_serial",
        value=diag.data["serial"],
    )
    _retry(tb, log, order["order"], "resource_allocate")


def credit(tb, order, diag, log):
    _retry(tb, log, order["order"], "credit_check")


def stale(tb, order, diag, log):
    _retry(tb, log, order["order"], "activate")


def duplicate(tb, order, diag, log):
    _do(
        tb,
        log,
        "update_order_field",
        order_id=order["order"],
        field="duplicate_of",
        value=diag.data["original"],
    )


FIXES = {
    "address_mismatch": address,
    "feature_code_mismatch": features,
    "number_reservation_conflict": number,
    "port_unavailable": port,
    "device_serial_missing": device,
    "credit_check_timeout": credit,
    "stale_provisioning_timeout": stale,
    "duplicate_order": duplicate,
}


def apply_fix(tb: Toolbox, order: dict, diag: Diag) -> list[dict]:
    log: list[dict] = []
    FIXES[diag.type](tb, order, diag, log)
    return log
