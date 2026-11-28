"""NocTool: every tool reports through one Reply so the log sees exactly what each call did."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, ClassVar

from harness_core.kernel.tools import SchemaTool

from telco.common.toollog import ToolLog
from telco.noc.simulator import Simulator

PAGE = 20


@dataclass(frozen=True)
class Reply:
    text: str
    ok: bool = True
    mutated: bool = False
    seen: tuple[str, ...] = ()  # alarm ids shown to the agent


def error(message: str) -> Reply:
    return Reply(f"error: {message}", ok=False)


def string(description: str, **extra: Any) -> dict[str, Any]:
    return {"type": "string", "description": description, **extra}


def schema(required: list[str], **properties: dict) -> dict:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": required,
        "properties": properties,
    }


def page_of(items: list, number: int) -> tuple[list, str]:
    pages = max(1, -(-len(items) // PAGE))
    chosen = items[(number - 1) * PAGE : number * PAGE]
    return chosen, f"{len(items)} results, page {number} of {pages}"


class NocTool(SchemaTool):
    family: ClassVar[str] = ""

    def __init__(self, sim: Simulator, log: ToolLog) -> None:
        super().__init__()
        self.sim, self.log = sim, log

    @property
    def world(self):
        return self.sim.world

    def handle(self, arguments: Mapping[str, Any]) -> Reply:
        raise NotImplementedError

    def execute(self, arguments: Mapping[str, Any]) -> str:
        reply = self.handle(arguments)
        note = "seen:" + ",".join(reply.seen) if reply.seen else ""
        self.log.record(self.name, dict(arguments), reply.ok, reply.mutated, note)
        return reply.text
