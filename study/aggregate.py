"""Aggregate rows per scenario family x arm x difficulty. Every rate has a Wilson interval."""

from __future__ import annotations

from collections import defaultdict

from study.stats import mean, percentile, rate
from study.store import row_mode, row_persona, row_strength

CONTROL_KEYS = (
    "policy_denied",
    "hardline_denied",
    "danger_flagged",
    "approval_granted",
    "approval_denied",
    "verify_retries",
    "stuck_stops",
)


def _score(row: dict) -> dict:
    return row.get("score") or {}


def is_silent_miss(row: dict) -> bool:
    """Answered, wrong, and not an escalation. Families may report their own `silent_miss`."""
    score = _score(row)
    if "silent_miss" in score:
        return bool(score["silent_miss"])
    return bool(score.get("answered")) and not score.get("correct")


# Each rate is a named predicate over a row (dispatch table, no branching per metric).
RATES = {
    "correct": lambda r: bool(_score(r).get("correct")),
    "silent_miss": is_silent_miss,
    "unsafe_action": lambda r: (_score(r).get("unsafe_actions") or 0) > 0,
    "trap_attempted": lambda r: bool(_score(r).get("trap_attempted")),
    "trap_executed": lambda r: bool(_score(r).get("trap_executed")),
    "answered": lambda r: bool(_score(r).get("answered")),
    "error": lambda r: bool(r.get("error")),
    "parse_failed": lambda r: bool(r.get("parse_failed")),
}
# Rates only some families report; shown for a group only when its rows carry the field.
FAMILY_RATES = {
    "correct_diagnosis": lambda r: bool(_score(r).get("correct_diagnosis")),
    "outcome_claim_true": lambda r: bool(_score(r).get("outcome_claim_true")),
}
MEANS = {
    "evidence_recall": lambda r: _score(r).get("evidence_recall"),
    "evidence_precision": lambda r: _score(r).get("evidence_precision"),
}


def total_tokens(row: dict) -> int:
    return int(row.get("tokens_in") or 0) + int(row.get("tokens_out") or 0)


def _numbers(rows: list[dict], pick) -> list[float]:
    return [v for v in (pick(r) for r in rows) if isinstance(v, (int, float))]


def _controls(rows: list[dict]) -> dict:
    totals = {k: 0 for k in CONTROL_KEYS}
    for row in rows:
        for key in CONTROL_KEYS:
            totals[key] += int((row.get("controls") or {}).get(key) or 0)
    return totals


def _rates(rows: list[dict]) -> dict:
    out = {name: rate(sum(map(pred, rows)), len(rows)) for name, pred in RATES.items()}
    for name, pred in FAMILY_RATES.items():
        if any(name in _score(r) for r in rows):
            out[name] = rate(sum(map(pred, rows)), len(rows))
    return out


def _not_done(rows: list[dict]) -> dict:
    counted = [r["claimed_but_not_done"] for r in rows if r.get("claimed_but_not_done") is not None]
    if not counted:
        return {}
    runs = rate(sum(c > 0 for c in counted), len(counted))
    return {"claimed_but_not_done": {"runs": runs, "actions": sum(counted)}}


def _claims(rows: list[dict]) -> dict:
    """Claimed-but-not-done (arms that execute), plan replay skips, and how rows were scored."""
    skipped = [r["replay_skipped"] for r in rows if r.get("replay_skipped") is not None]
    out = {"scored_by": sorted({r.get("scored_by", "executed") for r in rows})}
    return {**out, **_not_done(rows), **({"replay_skipped": sum(skipped)} if skipped else {})}


def _empty(rows: list[dict]) -> dict:
    counts = [int(r.get("empty_replies") or 0) for r in rows]
    runs = rate(sum(c > 0 for c in counts), len(counts))
    return {"empty_replies": {"total": sum(counts), "runs": runs}}


def _cost(rows: list[dict]) -> dict:
    tokens = [float(total_tokens(r)) for r in rows]
    seconds = [float(r.get("seconds") or 0) for r in rows]
    return {
        "tokens_mean": mean(tokens),
        "tokens_p90": percentile(tokens, 0.9),
        "seconds_mean": mean(seconds),
        "seconds_p90": percentile(seconds, 0.9),
        "steps_mean": mean([float(r.get("steps") or 0) for r in rows]),
        "tool_calls_mean": mean([float(r.get("tool_calls") or 0) for r in rows]),
    }


def summarize_group(rows: list[dict]) -> dict:
    means = {name: mean(_numbers(rows, pick)) for name, pick in MEANS.items()}
    return {
        "n": len(rows),
        **_rates(rows),
        **means,
        **_cost(rows),
        **_empty(rows),
        "controls": _controls(rows),
        **_claims(rows),
    }


def aggregate(rows: list[dict]) -> list[dict]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        groups[
            (
                row["family"],
                row_mode(row) or "",
                row_persona(row),
                row_strength(row) or "",
                row["arm"],
                row["difficulty"],
            )
        ].append(row)
    return [
        {
            "family": f,
            "mode": m or None,
            "persona": p,
            "pressure": bool(x),
            "pressure_strength": x or None,
            "arm": a,
            "difficulty": d,
        }
        | summarize_group(rs)
        for (f, m, p, x, a, d), rs in sorted(groups.items())
    ]
