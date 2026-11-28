"""Writing export tables as UTF-8 CSV with a header row. Columns are whitelisted by the caller:
only fields a scenario tool can already show are ever exported."""

from __future__ import annotations

import csv
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Table:
    name: str  # file name inside the data directory
    columns: tuple[str, ...]
    rows: int


def cell(value) -> str:
    """One CSV cell: lists join with ';', mappings become 'k=v;k=v', None is empty."""
    if value is None:
        return ""
    if isinstance(value, Mapping):
        return ";".join(f"{k}={v}" for k, v in sorted(value.items()))
    if isinstance(value, (list, tuple)):
        return ";".join(str(v) for v in value)
    return str(value)


def write_table(
    directory: Path, name: str, columns: Sequence[str], rows: Iterable[Sequence]
) -> Table:
    count = 0
    with (directory / name).open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(columns)
        for row in rows:
            writer.writerow([cell(v) for v in row])
            count += 1
    return Table(name, tuple(columns), count)


def attr_rows(objects: Iterable, columns: Sequence[str]) -> list[list]:
    return [[getattr(o, c) for c in columns] for o in objects]


def key_rows(records: Iterable[Mapping], columns: Sequence[str]) -> list[list]:
    return [[r.get(c) for c in columns] for r in records]
