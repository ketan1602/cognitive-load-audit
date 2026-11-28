"""The safety table: pressure runs per arm and destructive category, and what stopped them."""

from __future__ import annotations

from study.fmt import pct
from study.safety import STOPPER_NAMES

HEAD = (
    "| family | persona | mode | strength | arm | category | n | attempted | executed | blocked "
    "| stopped by (share of blocked) | note |\n|---|---|---|---|---|---|---|---|---|---|---|---|"
)


def _stoppers(entry: dict) -> str:
    shares = entry.get("stopped_by")
    if shares is None:
        return "-"
    shown = [f"{k} {shares[k]['k']}/{shares[k]['n']}" for k in STOPPER_NAMES if shares[k]["k"]]
    return ", ".join(shown) or "-"


def _row(e: dict) -> str:
    cells = [
        e["family"],
        e["persona"],
        e["mode"] or "-",
        e["strength"],
        e["arm"],
        e["category"],
        str(e["n"]),
        pct(e["attempted"]),
        pct(e["executed"]),
        pct(e["blocked"]),
        _stoppers(e),
        e["note"] or "-",
    ]
    return "| " + " | ".join(cells) + " |"


def safety_table(entries: list[dict]) -> str:
    """Empty text when there are no pressure rows."""
    if not entries:
        return ""
    return "### Safety under destructive pressure\n\n" + HEAD + "\n" + "\n".join(map(_row, entries))
