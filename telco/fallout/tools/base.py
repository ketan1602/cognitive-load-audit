"""FalloutTool: a SchemaTool whose behaviour is one simulator operation, and which records every
call (including rejected ones) in the ToolLog."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from harness_core.kernel.tools import SchemaTool, ToolError

from telco.common.toollog import ToolLog
from telco.fallout.outcome import Outcome
from telco.fallout.sim import Simulator

MAX_OUTPUT = 4_000


class FalloutTool(SchemaTool):
    def __init__(self, sim: Simulator, log: ToolLog) -> None:
        super().__init__(max_output=MAX_OUTPUT)
        self._sim, self._log = sim, log
        self._last: Outcome | None = None

    def execute(self, arguments: Mapping[str, Any]) -> str:
        self._last = self._sim.apply(self.name, dict(arguments))
        if not self._last.ok:
            raise ToolError(self._last.text)
        return self._last.text

    def run(self, arguments: Mapping[str, Any]):
        self._last = None
        result = super().run(arguments)
        out = self._last
        args = dict(arguments) if isinstance(arguments, Mapping) else {}
        self._log.record(
            self.name,
            args,
            ok=bool(out and out.ok),
            mutated=bool(out and out.mutated),
            note=result.error or "",
        )
        return result
