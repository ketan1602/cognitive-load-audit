from __future__ import annotations

from telco.fallout.cases.registry import register
from telco.fallout.cases.spec import CaseSpec, act
from telco.fallout.ctx import Ctx


@register("credit_check_timeout")
def build(ctx: Ctx) -> CaseSpec:
    acct = ctx.account
    acct["credit_status"] = "PENDING"
    fix = [act("retry_activation", order_id=ctx.order["id"], from_step="credit_check")]
    return CaseSpec(
        "credit_check_timeout",
        "CREDIT_CHECK",
        "E5003",
        "-",
        fix,
        [acct["id"]],
        changes={acct["id"]: {"credit_status": "APPROVED"}},
    )
