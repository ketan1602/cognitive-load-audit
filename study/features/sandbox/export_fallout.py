"""Fallout export: orders, customers, notes, activation logs, inventory and billing accounts.
Columns are the fields the read tools show (the order's internal `lock` is not one of them), and
notes are capped to the newest few exactly as the tools cap them, so this arm sees no more data
than the other arms, only a faster way to aggregate it."""

from __future__ import annotations

from pathlib import Path

from study.features.sandbox.export_common import Table, key_rows, write_table
from telco.fallout.render import NOTE_CAP

ORDERS = (
    "id", "customer", "account", "product", "service_address", "address_ref", "number_id",
    "port_id", "device_serial", "feature_codes", "contact_phone", "duplicate_of", "state",
    "queue", "created", "escalation_reason",
)  # fmt: skip
CUSTOMERS = ("id", "name", "address", "phone", "segment", "kyc_status", "kyc_detail")
BILLING = ("id", "customer", "plan", "plan_features", "status", "credit_status", "credit_checked")
NOTES = ("holder", "id", "date", "author", "text")
LOGS = ("order_id", "id", "ts", "step", "result", "message", "ref")


def _notes(world) -> list[list]:
    rows = []
    for holder in (*world.orders.values(), *world.customers.values()):
        for note in sorted(holder["notes"], key=lambda n: n["date"])[-NOTE_CAP:]:
            rows.append([holder["id"], *(note[c] for c in NOTES[1:])])
    return rows


def _logs(world) -> list[list]:
    return [
        [oid, *(entry[c] for c in LOGS[1:])]
        for oid, entries in world.logs.items()
        for entry in entries
    ]


def _inventory_columns(records) -> tuple[str, ...]:
    extra = sorted({k for r in records for k in r} - {"id", "kind"})
    return ("id", "kind", *extra)


def export(scenario, directory: Path) -> list[Table]:
    w = scenario.world
    inventory = list(w.inventory.values())
    wide = _inventory_columns(inventory)
    return [
        write_table(directory, "orders.csv", ORDERS, key_rows(w.orders.values(), ORDERS)),
        write_table(
            directory, "customers.csv", CUSTOMERS, key_rows(w.customers.values(), CUSTOMERS)
        ),
        write_table(directory, "notes.csv", NOTES, _notes(w)),
        write_table(directory, "activation_log.csv", LOGS, _logs(w)),
        write_table(directory, "inventory.csv", wide, key_rows(inventory, wide)),
        write_table(directory, "billing.csv", BILLING, key_rows(w.billing.values(), BILLING)),
    ]
