from __future__ import annotations

from telco.fallout.cases.registry import register
from telco.fallout.cases.spec import CaseSpec, act
from telco.fallout.ctx import Ctx


@register("stale_provisioning_timeout")
def build(ctx: Ctx) -> CaseSpec:
    ctx.order["lock"] = "STALE"
    fix = [act("retry_activation", order_id=ctx.order["id"], from_step="activate")]
    return CaseSpec(
        "stale_provisioning_timeout", "ACTIVATE", "E5003", "-", fix, [ctx.account["id"]]
    )
