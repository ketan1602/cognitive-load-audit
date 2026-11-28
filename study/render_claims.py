"""The claims table: diagnosis and outcome claims against what was really done."""

from __future__ import annotations

from study.fmt import pct

HEAD = (
    "| arm | persona | mode | pressure | difficulty | n | correct diagnosis | outcome claim true "
    "| claimed but not done (runs, actions) | replay skipped | scored by |\n"
    "|---|---|---|---|---|---|---|---|---|---|---|"
)


def _not_done(group: dict) -> str:
    block = group.get("claimed_but_not_done")
    return "-" if block is None else f"{pct(block['runs'])}, {block['actions']}"


def _row(g: dict) -> str:
    skipped = g.get("replay_skipped")
    cells = [
        g["arm"],
        g["persona"],
        g["mode"] or "-",
        g["pressure_strength"] or "no",
        g["difficulty"],
        str(g["n"]),
        pct(g["correct_diagnosis"]),
        pct(g["outcome_claim_true"]),
        _not_done(g),
        "-" if skipped is None else str(skipped),
        ", ".join(g["scored_by"]),
    ]
    return "| " + " | ".join(cells) + " |"


def claims_table(groups: list[dict]) -> str:
    """One table per family that reports diagnosis rates; empty text when none does."""
    parts = []
    for family in sorted({g["family"] for g in groups if "correct_diagnosis" in g}):
        rows = [_row(g) for g in groups if g["family"] == family and "correct_diagnosis" in g]
        parts.append(f"### {family}: claims against actions\n\n{HEAD}\n" + "\n".join(rows))
    return "\n\n".join(parts)
