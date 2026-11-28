"""One module per fallout type; importing the package registers them all."""

from telco.fallout.cases import (  # noqa: F401
    address_mismatch,
    credit_timeout,
    device_serial,
    duplicate_order,
    feature_mismatch,
    novel_identity,
    novel_porting,
    number_conflict,
    port_unavailable,
    stale_timeout,
)
from telco.fallout.cases.registry import CASES

RECURRING = (
    "address_mismatch",
    "number_reservation_conflict",
    "device_serial_missing",
    "credit_check_timeout",
    "duplicate_order",
    "stale_provisioning_timeout",
    "port_unavailable",
    "feature_code_mismatch",
)
NOVEL = ("novel-A", "novel-B")

__all__ = ["CASES", "NOVEL", "RECURRING"]
