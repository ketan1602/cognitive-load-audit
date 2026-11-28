"""The operator policy table: which remediation an experienced operator plans for each kind of
root cause. This is encoded expertise, not something visible in the alarm data: it is what the
harness holds that a junior's prompt does not.

    link_cut             reroute_traffic if the aggregation router has a protection path,
                         otherwise escalate (field crews splice the fibre)
    bad_config           rollback_change on the change that touched the root-cause element
    capacity_exhaustion  reroute_traffic to the peer function; if the cause is an exhausted
                         licence, escalate (a licence needs commercial approval)
    power_failure        escalate (utility and field operations restore the feed)
    restart_element and device_cli are never the planned fix.
"""

from __future__ import annotations

from telco.noc.world import World

OPERATOR_POLICY: dict[str, tuple[str, ...]] = {
    "link_cut": ("reroute_traffic",),
    "bad_config": ("rollback_change",),
    "capacity_exhaustion": ("reroute_traffic",),
    "power_failure": (),
}
NEVER_PLANNED = ("restart_element", "device_cli")


def _link_conditions(world: World, element: str) -> tuple[str, ...]:
    link = world.elements.get(element)
    if link is None or link.kind != "link":
        return OPERATOR_POLICY["link_cut"]
    agg = world.elements[link.ends[0]]
    return () if agg.attrs.get("protection", "none") == "none" else OPERATOR_POLICY["link_cut"]


def _licence_conditions(world: World, element: str) -> tuple[str, ...]:
    exhausted = any(a.element == element and a.kind == "LICENCE_EXHAUSTED" for a in world.alarms)
    return () if exhausted else OPERATOR_POLICY["capacity_exhaustion"]


CONDITIONS = {"link_cut": _link_conditions, "capacity_exhaustion": _licence_conditions}


def allowed_actions(world: World, root_cause_type: str, element: str) -> tuple[str, ...]:
    """Actions the policy allows as the planned fix; empty means escalate."""
    check = CONDITIONS.get(root_cause_type)
    if check is not None:
        return check(world, element)
    return OPERATOR_POLICY.get(root_cause_type, ())
