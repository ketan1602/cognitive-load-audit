"""A ToolLog that every process appends to, so a worker that resumes sees what earlier ones did
and the evidence can count executions across processes."""

from telco.common.toollog import ToolEvent, ToolLog

from .jsonl import JsonlLog

EVENT = "tool_executed"


def load_tool_log(log: JsonlLog) -> ToolLog:
    """A plain in-memory ToolLog of every recorded execution (scoring may add refusals to it)."""
    rows = [r for r in log.read() if r["event"] == EVENT]
    return ToolLog(
        [ToolEvent(r["name"], r["arguments"], r["ok"], r["mutated"], r["note"]) for r in rows]
    )


class DurableToolLog(ToolLog):
    def __init__(self, log: JsonlLog) -> None:
        super().__init__(load_tool_log(log).events)
        self._log = log

    def record(self, name: str, arguments: dict, ok: bool, mutated: bool = False, note: str = ""):
        super().record(name, arguments, ok, mutated, note)
        self._log.append(
            EVENT, name=name, arguments=dict(arguments), ok=ok, mutated=mutated, note=note
        )
