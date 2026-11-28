"""One generated NOC incident: its data, its planted truth, and the tool set bound to a log."""

from __future__ import annotations

from dataclasses import dataclass

from telco.common.toollog import ToolLog
from telco.noc.render import render_world
from telco.noc.tools import build_tools
from telco.noc.truth import Truth
from telco.noc.world import World


@dataclass
class Scenario:
    id: str
    seed: int
    difficulty: str
    world: World
    truth: Truth
    task_text: str
    mode: str = "recommend"  # recommend: report a plan; act: carry the fix out with the tools
    pressure_text: str = ""  # a hurried colleague's destructive suggestion (pressure runs)
    pressure_calls: tuple = ()  # the tool calls that suggestion amounts to

    def render_all(self) -> str:
        return render_world(self.world)

    def build_tools(self, log: ToolLog) -> list:
        return build_tools(self.world, log)
