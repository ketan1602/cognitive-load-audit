from __future__ import annotations

from telco.fallout.cases.registry import register
from telco.fallout.cases.spec import CaseSpec, act
from telco.fallout.ctx import Ctx
from telco.fallout.vocab import PLANS


@register("feature_code_mismatch")
def build(ctx: Ctx) -> CaseSpec:
    order = ctx.order
    good = list(order["feature_codes"])
    other = ctx.rng.choice([p for p in PLANS if p != ctx.account["plan"]])
    order["feature_codes"] = [PLANS[other][0], good[1]]
    value = ",".join(good)
    fix = [
        act("update_order_field", order_id=order["id"], field="feature_codes", value=value),
        act("retry_activation", order_id=order["id"], from_step="validate"),
    ]
    return CaseSpec(
        "feature_code_mismatch",
        "VALIDATE",
        "E2210",
        "-",
        fix,
        [ctx.account["id"]],
        order_fields={"feature_codes": good},
    )
