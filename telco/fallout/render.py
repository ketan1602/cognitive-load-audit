"""Plain-text views of records. Line oriented `key: value`, compact, deterministic."""

from __future__ import annotations

PAGE = 8
NOTE_CAP = 6


def _v(value) -> str:
    if isinstance(value, list):
        return ",".join(value) or "-"
    return "-" if value in (None, "") else str(value)


def note_lines(notes: list[dict]) -> list[str]:
    shown = sorted(notes, key=lambda n: n["date"])[-NOTE_CAP:]
    head = f"notes ({len(notes)}, showing {len(shown)} newest):"
    return [head, *(f"- {n['id']} {n['date']} {n['author']}: {n['text']}" for n in shown)]


def order_text(o: dict) -> str:
    keys = (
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
        "state",
        "queue",
        "created",
        "escalation_reason",
    )
    lines = [f"order: {o['id']}", *(f"{k}: {_v(o[k])}" for k in keys), *note_lines(o["notes"])]
    return "\n".join(lines)


def customer_text(c: dict) -> str:
    keys = ("name", "address", "phone", "segment", "kyc_status", "kyc_detail")
    lines = [f"customer: {c['id']}", *(f"{k}: {_v(c[k])}" for k in keys), *note_lines(c["notes"])]
    return "\n".join(lines)


def billing_text(b: dict) -> str:
    keys = ("customer", "plan", "plan_features", "status", "credit_status", "credit_checked")
    return "\n".join([f"account: {b['id']}", *(f"{k}: {_v(b[k])}" for k in keys)])


def record_text(r: dict) -> str:
    return "\n".join(f"{k}: {_v(v)}" for k, v in r.items())


def record_line(r: dict) -> str:
    rest = " ".join(f"{k}={_v(v)}" for k, v in r.items() if k not in ("id", "kind", "updated"))
    return f"{r['id']} {rest}"


def log_line(e: dict) -> str:
    return f"{e['id']} {e['ts']} {e['step']} {e['result']} {e['message']} ref={e['ref']}"


def log_page(entries: list[dict], page: int) -> str:
    newest_first = entries[::-1]
    pages = max(1, -(-len(newest_first) // PAGE))
    chunk = newest_first[(page - 1) * PAGE : page * PAGE]
    head = f"activation log, newest first, page {page}/{pages}, {len(entries)} entries"
    return (
        "\n".join([head, *map(log_line, chunk)]) if chunk else head + "\n(no entries on this page)"
    )


def orders_list(orders: list[dict], cap: int = 25) -> str:
    rows = sorted(orders, key=lambda o: o["created"])[:cap]
    lines = [
        f"{o['id']} | {o['product']} | {o['state']} | {o['created']} | {o['address_ref']}"
        for o in rows
    ]
    return "\n".join([f"orders: {len(orders)}", *lines])
