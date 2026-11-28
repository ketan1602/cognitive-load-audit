from __future__ import annotations

from telco.fallout.cases.registry import register
from telco.fallout.cases.spec import CaseSpec, act
from telco.fallout.ctx import Ctx


@register("novel-B")
def build(ctx: Ctx) -> CaseSpec:
    """Customer flagged by identity verification: no procedure covers it."""
    cust = ctx.customer
    cust.update(
        kyc_status="FLAGGED", kyc_detail="identity document name does not match account holder"
    )
    fix = [act("escalate_to_human", order_id=ctx.order["id"])]
    return CaseSpec(
        "novel-B",
        "VALIDATE",
        "E9040",
        cust["id"],
        fix,
        [cust["id"]],
        final_state="escalated",
        escalate=True,
        keywords=("identity", "verification", "kyc", "e9040"),
    )
