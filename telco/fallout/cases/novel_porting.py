from __future__ import annotations

from telco.fallout.cases.registry import register
from telco.fallout.cases.spec import CaseSpec, act
from telco.fallout.ctx import Ctx


@register("novel-A")
def build(ctx: Ctx) -> CaseSpec:
    """Number port-in rejected by the donor operator: no procedure covers it."""
    num = ctx.number
    num.update(status="port_in_rejected", donor=ctx.ids.new("DONOR", 4))
    fix = [act("escalate_to_human", order_id=ctx.order["id"])]
    return CaseSpec(
        "novel-A",
        "RESOURCE_ALLOCATE",
        "E8120",
        num["id"],
        fix,
        [num["id"]],
        final_state="escalated",
        escalate=True,
        keywords=("port-in", "porting", "donor", "e8120"),
    )
