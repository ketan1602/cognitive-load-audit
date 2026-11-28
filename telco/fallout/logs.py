"""Activation log assembly: passed steps, resolved transients, the real failure, a trailer."""

from __future__ import annotations

from telco.fallout.clock import stamp
from telco.fallout.ctx import Ctx
from telco.fallout.vocab import ERRORS, HINTS, STEPS

TRANSIENT_CODES = {
    "CREDIT_CHECK": ("E5003",),
    "VALIDATE": ("E2210", "E3301"),
    "RESOURCE_ALLOCATE": ("E4091", "E4404"),
    "ACTIVATE": ("E5003",),
}


def entry(oid: str, seq: int, ts: str, step: str, result: str, message: str = "-", ref: str = "-"):
    code = message.split(" ", 1)[0] if result == "FAIL" else "-"
    return {
        "id": f"ACT-{oid[4:]}-{seq:02d}",
        "ts": ts,
        "step": step,
        "result": result,
        "code": code,
        "message": message,
        "ref": ref,
    }


def failure_text(ctx: Ctx, code: str) -> str:
    text = f"{code} {ERRORS[code]}"
    if ctx.profile.hints and code in HINTS:
        text += f" ({ctx.rng.choice(HINTS[code])})"
    return text


def _plan(ctx: Ctx, step: str, code: str, ref: str, transients: int) -> list[tuple]:
    last = STEPS.index(step)
    extra = [ctx.rng.randrange(last + 1) for _ in range(transients)]
    rows: list[tuple] = []
    for i, name in enumerate(STEPS[: last + 1]):
        for _ in range(extra.count(i)):
            code_t = ctx.rng.choice(TRANSIENT_CODES[name])
            rows.append((name, "FAIL", f"{code_t} {ERRORS[code_t]} (auto-retried)", "-"))
        rows.append(
            (name, "FAIL", failure_text(ctx, code), ref) if i == last else (name, "OK", "-", "-")
        )
    rows.append(("QUEUE", "INFO", "routed to FALLOUT-L1 after auto-retry limit", "-"))
    return rows


def build_log(ctx: Ctx, oid: str, step: str, code: str, ref: str, transients: int) -> list[dict]:
    minutes, out = -140.0, []
    for seq, (name, result, message, rref) in enumerate(_plan(ctx, step, code, ref, transients), 1):
        minutes += ctx.rng.uniform(1.0, 3.0)
        out.append(entry(oid, seq, stamp(minutes), name, result, message, rref))
    return out


def failing_id(entries: list[dict]) -> str:
    return [e for e in entries if e["result"] == "FAIL"][-1]["id"]
