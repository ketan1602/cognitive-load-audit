"""The mutating steps of each operator procedure, as data (tool, fixed arguments), in order.

This is the machine-readable form of the procedures in procedures_a/procedures_b; a test keeps
the two in agreement. Notes on the order (add_note) are always allowed and never listed."""

from __future__ import annotations

Step = tuple[str, dict]

PROCEDURE_STEPS: dict[str, tuple[Step, ...]] = {
    "address_mismatch": (
        ("update_order_field", {"field": "service_address"}),
        ("retry_activation", {"from_step": "validate"}),
    ),
    "feature_code_mismatch": (
        ("update_order_field", {"field": "feature_codes"}),
        ("retry_activation", {"from_step": "validate"}),
    ),
    "number_reservation_conflict": (
        ("release_number", {}),
        ("retry_activation", {"from_step": "resource_allocate"}),
    ),
    "port_unavailable": (
        ("reassign_port", {}),
        ("retry_activation", {"from_step": "resource_allocate"}),
    ),
    "device_serial_missing": (
        ("update_order_field", {"field": "device_serial"}),
        ("retry_activation", {"from_step": "resource_allocate"}),
    ),
    "credit_check_timeout": (("retry_activation", {"from_step": "credit_check"}),),
    "duplicate_order": (("update_order_field", {"field": "duplicate_of"}),),
    "stale_provisioning_timeout": (("retry_activation", {"from_step": "activate"}),),
}


def describe(step: Step) -> str:
    tool, fixed = step
    return f"{tool}({', '.join(f'{k}={v}' for k, v in fixed.items())})"
