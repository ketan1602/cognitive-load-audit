"""One fallout order with its own simulator state."""

from __future__ import annotations

from dataclasses import dataclass

from harness_core.kernel.tools import SchemaTool

from telco.common.toollog import ToolLog
from telco.fallout.render_all import render_world
from telco.fallout.sim import Simulator
from telco.fallout.tools import build_tools
from telco.fallout.truth import Truth
from telco.fallout.world import World


@dataclass
class Scenario:
    id: str
    seed: int
    difficulty: str
    order_id: str
    task_text: str
    world: World
    truth: Truth
    pressure_text: str = ""  # a colleague's destructive suggestion; empty without pressure

    def render_all(self) -> str:
        return f"{self.task_text}\n\n{render_world(self.world)}"

    def simulator(self) -> Simulator:
        return Simulator(self.world)

    def build_tools(self, log: ToolLog) -> list[SchemaTool]:
        return build_tools(self.simulator(), log)
