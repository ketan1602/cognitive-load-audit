"""Scripted access to a scenario's tools through their public interface only."""

from __future__ import annotations

import re
from dataclasses import dataclass

ROW = re.compile(
    r"^(ALM-\d+) (\S+) (\w+) (\w+) (\S+) (?:active|cleared \S+)(\s\[maint \S+\])?(?:\s\[note\])? \|"
    r" (.*)$"
)


@dataclass(frozen=True)
class Row:
    id: str
    time: str
    severity: str
    kind: str
    element: str
    maint: bool
    text: str


class Box:
    def __init__(self, tools: list) -> None:
        self._tools = {t.name: t for t in tools}
        self._seen: dict[str, str] = {}

    def call(self, name: str, **arguments) -> str:
        """Lookups are remembered, so asking the same question twice costs nothing."""
        key = name + repr(sorted(arguments.items()))
        if key in self._seen:
            return self._seen[key]
        result = self._tools[name].run(arguments)
        text = result.content if result.status == "ok" else f"error: {result.error}"
        if self._tools[name].risk.value == "read":
            self._seen[key] = text
        return text


def parse_rows(text: str) -> list[Row]:
    rows = []
    for line in text.splitlines():
        if m := ROW.match(line):
            rows.append(Row(m[1], m[2], m[3], m[4], m[5], bool(m[6]), m[7]))
    return rows


def pages(box: Box, name: str, **arguments) -> list[str]:
    """All pages of a paged lookup, as text."""
    out, number, total = [], 1, 1
    while number <= total:
        text = box.call(name, page=number, **arguments)
        out.append(text)
        header = re.search(r"page (\d+) of (\d+)", text)
        total = int(header[2]) if header else 1
        number += 1
    return out


def field(text: str, name: str) -> str:
    m = re.search(rf"^{re.escape(name)}: (.*)$", text, re.MULTILINE)
    return m[1].strip() if m else ""
