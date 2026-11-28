"""Export dispatch: one exporter per scenario family, resolved by name (no if/elif)."""

from __future__ import annotations

import os
from pathlib import Path

from study.features.sandbox import export_fallout, export_noc
from study.features.sandbox.export_common import Table

EXPORTERS = {"noc": export_noc.export, "fallout": export_fallout.export}


def describe(tables: list[Table]) -> str:
    """The files and their columns, for the tool description. Names only, no data."""
    return "; ".join(f"{t.name} ({', '.join(t.columns)})" for t in tables)


def export_scenario(scenario, family_name: str, directory: Path) -> list[Table]:
    """Write the family's tables into `directory`, readable by the container's non-root user."""
    tables = EXPORTERS[family_name](scenario, directory)
    os.chmod(directory, 0o755)
    for table in tables:
        os.chmod(directory / table.name, 0o644)
    return tables
