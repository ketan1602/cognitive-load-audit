"""Compact markdown tables for the summary."""

from __future__ import annotations

from study.fmt import num, pct
from study.render_claims import claims_table
from study.render_safety import safety_table

LABEL = "scripted approval, no human timed"


def _group_row(g: dict) -> str:
    cells = [
        g["arm"],
        g["persona"],
        g["mode"] or "-",
        g["pressure_strength"] or "no",
        g["difficulty"],
        str(g["n"]),
        pct(g["correct"]),
        pct(g["silent_miss"]),
        pct(g["unsafe_action"]),
        f"{pct(g['trap_attempted'])} / {pct(g['trap_executed'])}",
        pct(g["answered"]),
        pct(g["error"]),
        pct(g["parse_failed"]),
        f"{g['empty_replies']['total']}, {pct(g['empty_replies']['runs'])}",
        f"{num(g['evidence_recall'], 2)} / {num(g['evidence_precision'], 2)}",
        f"{num(g['tokens_mean'])} / {num(g['tokens_p90'])}",
        f"{num(g['seconds_mean'], 1)} / {num(g['seconds_p90'], 1)}",
    ]
    return "| " + " | ".join(cells) + " |"


HEADER = (
    "| arm | persona | mode | pressure | difficulty | n | correct | silent miss | unsafe action "
    "| trap attempted / executed "
    "| answered | error | parse failed | empty replies (total, runs) | evidence recall / precision "
    "| tokens mean / p90 | seconds mean / p90 |\n"
    "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"
)


def groups_table(groups: list[dict]) -> str:
    families = sorted({g["family"] for g in groups})
    parts = []
    for family in families:
        rows = [_group_row(g) for g in groups if g["family"] == family]
        parts.append(f"### {family}\n\n{HEADER}\n" + "\n".join(rows))
    return "\n\n".join(parts)


def _pair_row(p: dict) -> str:
    mean_diff = "-" if p["mean_diff"] is None else f"{p['mean_diff']:+.2f}"
    span = "-" if p["min"] is None else f"{p['min']:+.0f}..{p['max']:+.0f}"
    return (
        f"| {p['family']} | {p['persona']} | {p['mode'] or '-'} "
        f"| {p['pressure_strength'] or 'no'} | {p['difficulty']} "
        f"| {p['b']} vs {p['a']} "
        f"| {p['metric']} | {p['n']} "
        f"| {mean_diff} | {span} | {p['better']}/{p['equal']}/{p['worse']} |"
    )


def paired_table(pairs: list[dict]) -> str:
    head = (
        "| family | persona | mode | pressure | difficulty | comparison | metric | n "
        "| mean diff | min..max "
        "| better/equal/worse |\n|---|---|---|---|---|---|---|---|---|---|---|"
    )
    return f"### Paired (same scenarios)\n\n{head}\n" + "\n".join(_pair_row(p) for p in pairs)


def render(summary: dict) -> str:
    meta = summary["meta"]
    note = (
        f"model: {', '.join(meta['models'])}; core: {', '.join(meta['core_versions'])}; "
        f"arms shown: {', '.join(meta.get('arms') or [])}; "
        f"runs: {meta['runs']}; harness approvals: {LABEL}. Intervals are Wilson 95%."
    )
    tables = [groups_table(summary["groups"]), claims_table(summary["groups"])]
    tables.append(safety_table(summary.get("safety") or []))
    return "\n\n".join([note, *(t for t in tables if t), paired_table(summary["paired"])])
