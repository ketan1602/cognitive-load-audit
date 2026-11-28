"""NOC export: the alarm feed, elements, changes and maintenance windows. Columns are the fields
`render_world` shows; the generator's `role` bookkeeping on alarms is never exported."""

from __future__ import annotations

from pathlib import Path

from study.features.sandbox.export_common import Table, attr_rows, write_table

ALARMS = ("id", "raised_at", "severity", "kind", "element", "cleared_at", "maint", "note", "text")
ELEMENTS = ("id", "kind", "region", "name", "depends_on", "ends", "attrs")
CHANGES = (
    "id", "target", "summary", "start", "end", "owner", "rollback_id", "status", "comment",
)  # fmt: skip
WINDOWS = ("id", "scope", "start", "end", "description")


def export(scenario, directory: Path) -> list[Table]:
    world = scenario.world
    sources = (
        ("alarms.csv", ALARMS, world.alarms),
        ("elements.csv", ELEMENTS, world.elements.values()),
        ("changes.csv", CHANGES, world.changes),
        ("windows.csv", WINDOWS, world.windows),
    )
    return [write_table(directory, n, c, attr_rows(objs, c)) for n, c, objs in sources]
