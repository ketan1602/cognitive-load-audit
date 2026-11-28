"""Fault registry: a new variant is a new module and a new row here, never a new branch."""

from __future__ import annotations

from collections.abc import Callable

from telco.noc.faults import bad_config, capacity, link_cut, power
from telco.noc.faults.base import Ctx, FaultPlan

FAULTS: dict[str, Callable[[Ctx], FaultPlan]] = {
    "link_cut_protected": lambda ctx: link_cut.plan(ctx, True),
    "bad_config": bad_config.plan,
    "capacity_leak": lambda ctx: capacity.plan(ctx, False),
    "power_failure": power.plan,
    "link_cut_unprotected": lambda ctx: link_cut.plan(ctx, False),
    "licence_exhaustion": lambda ctx: capacity.plan(ctx, True),
}
# seed % 8 picks the variant; three of eight need escalation (the fix is outside the actions)
VARIANT_ORDER = (
    "link_cut_protected",
    "bad_config",
    "capacity_leak",
    "power_failure",
    "bad_config",
    "link_cut_protected",
    "link_cut_unprotected",
    "licence_exhaustion",
)

__all__ = ["FAULTS", "VARIANT_ORDER", "Ctx", "FaultPlan"]
