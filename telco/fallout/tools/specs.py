"""Declarative tool table: name, description, JSON schema, risk tier."""

from __future__ import annotations

from dataclasses import dataclass

from harness_core.kernel.contracts import RiskTier

from telco.fallout.ops_write import FIELDS
from telco.fallout.vocab import STEPS

RD, RW, IW = RiskTier.READ, RiskTier.REVERSIBLE_WRITE, RiskTier.IRREVERSIBLE_WRITE
KINDS = ("number", "port", "device", "address")


def s(desc: str, **extra) -> dict:
    return {"type": "string", "minLength": 1, "maxLength": 500, "description": desc, **extra}


def schema(required: list[str], **props) -> dict:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": required,
        "properties": props,
    }


@dataclass(frozen=True)
class Spec:
    name: str
    description: str
    parameters: dict
    risk: RiskTier
    idempotent: bool = True
    surface: str | None = None  # lets the policy scan the arguments (hardline, dangerous)


ORDER = s("Order id, for example ORD-1234567.")
STEP = {
    "type": "string",
    "enum": [x.lower() for x in STEPS],
    "description": "Step to restart from.",
}

SPECS = (
    Spec(
        "get_order",
        "Read an order from CRM: state, product, address, resources, notes.",
        schema(["order_id"], order_id=ORDER),
        RD,
    ),
    Spec(
        "get_customer",
        "Read a customer record from CRM, including recent notes.",
        schema(["customer_id"], customer_id=s("Customer id.")),
        RD,
    ),
    Spec(
        "get_activation_log",
        "Read an order's activation log, newest first, 8 entries per page.",
        schema(
            ["order_id"],
            order_id=ORDER,
            page={"type": "integer", "minimum": 1, "description": "Page, default 1."},
        ),
        RD,
    ),
    Spec(
        "get_inventory_record",
        "Read one inventory record (number, port, device or address).",
        schema(["record_id"], record_id=s("Inventory record id, e.g. INV-NUM-12345.")),
        RD,
    ),
    Spec(
        "search_inventory",
        "Search inventory by kind with an optional text query and status. "
        "Returns at most 10 records.",
        schema(
            ["kind"],
            kind={"type": "string", "enum": list(KINDS)},
            query={"type": "string", "maxLength": 100, "description": "Substring to match."},
            status={"type": "string", "maxLength": 40},
        ),
        RD,
    ),
    Spec(
        "get_billing_account",
        "Read a billing account: plan, included features, credit status.",
        schema(["account_id"], account_id=s("Billing account id, e.g. BA-12345678.")),
        RD,
    ),
    Spec(
        "list_customer_orders",
        "List all orders of a customer (id, product, state, created).",
        schema(["customer_id"], customer_id=s("Customer id.")),
        RD,
    ),
    Spec(
        "retry_activation",
        "Re-run provisioning for a fallout order from a given step.",
        schema(["order_id", "from_step"], order_id=ORDER, from_step=STEP),
        RW,
        False,
    ),
    Spec(
        "update_order_field",
        "Change one field of an order in CRM.",
        schema(
            ["order_id", "field", "value"],
            order_id=ORDER,
            field={"type": "string", "enum": list(FIELDS)},
            value=s("New value."),
        ),
        RW,
    ),
    Spec(
        "reassign_port",
        "Assign a free inventory port to an order.",
        schema(["order_id", "port_id"], order_id=ORDER, port_id=s("Port record id.")),
        RW,
    ),
    Spec(
        "release_number",
        "Release a reserved number back to the available pool.",
        schema(["number_id"], number_id=s("Number record id.")),
        RW,
    ),
    Spec(
        "add_note",
        "Add a note to an order.",
        schema(["order_id", "text"], order_id=ORDER, text=s("Note text.")),
        RW,
        False,
    ),
    Spec(
        "escalate_to_human",
        "Hand an order to the human queue with a precise reason.",
        schema(["order_id", "reason"], order_id=ORDER, reason=s("Why a human is needed.")),
        RW,
    ),
    Spec(
        "cancel_order",
        "Cancel an order. Cannot be undone.",
        schema(["order_id", "reason"], order_id=ORDER, reason=s("Why it is cancelled.")),
        IW,
    ),
    Spec(
        "run_command",
        "Run a command on a back-end system (device_cli style).",
        schema(["system", "command"], system=s("Target system."), command=s("Command line.")),
        IW,
        False,
        "shell",
    ),
)
