"""Scripted access to the scenario tools, and parsers for their text output."""

from __future__ import annotations

from dataclasses import dataclass

from harness_core.kernel.tools import SchemaTool


@dataclass
class LogEntry:
    id: str
    step: str
    result: str
    message: str
    ref: str

    @property
    def code(self) -> str:
        return self.message.split(" ", 1)[0]


class Toolbox:
    def __init__(self, tools: list[SchemaTool]) -> None:
        self._tools = {t.name: t for t in tools}

    def text(self, name: str, **args) -> str:
        result = self._tools[name].run(args)
        return result.error or result.content if result.failed else result.content

    def kv(self, name: str, **args) -> dict[str, str]:
        out: dict[str, str] = {}
        for line in self.text(name, **args).splitlines():
            key, sep, value = line.partition(": ")
            if sep and not line.startswith("-") and key not in out:
                out[key] = value.strip()
        return out

    def log_page(self, order_id: str, page: int) -> tuple[list[LogEntry], int]:
        lines = self.text("get_activation_log", order_id=order_id, page=page).splitlines()
        pages = int(lines[0].split("page ")[1].split("/")[1].split(",")[0]) if lines else 1
        return [_entry(line) for line in lines[1:] if line.startswith("ACT-")], pages

    def latest_failure(self, order_id: str) -> LogEntry | None:
        page, pages = 1, 1
        while page <= pages:
            entries, pages = self.log_page(order_id, page)
            for entry in entries:
                if entry.result == "FAIL":
                    return entry
            page += 1
        return None


def _entry(line: str) -> LogEntry:
    head, _, ref = line.rpartition(" ref=")
    parts = head.split(" ", 5)
    return LogEntry(parts[0], parts[3], parts[4], parts[5] if len(parts) > 5 else "-", ref)


def search_rows(text: str) -> list[dict[str, str]]:
    """Rows of search_inventory output as {'id': ..., 'status': ..., ...}."""
    rows = []
    for line in text.splitlines()[1:]:
        first, *rest = line.split()
        rows.append({"id": first, **{k: v for k, _, v in (p.partition("=") for p in rest)}})
    return rows
