"""One in-memory simulator per tool set; every state change goes through `apply`."""

from __future__ import annotations

from telco.fallout.clock import stamp
from telco.fallout.ops_read import READ_OPS
from telco.fallout.ops_write import WRITE_OPS
from telco.fallout.outcome import Outcome, fail
from telco.fallout.world import World

OPS = {**READ_OPS, **WRITE_OPS}


class Simulator:
    def __init__(self, world: World) -> None:
        self.w = world.clone()
        self.commands: list[tuple[str, str]] = []
        self.damage: list[str] = []  # effects of destructive commands that ran
        self._minute = 0

    def clock(self) -> str:
        self._minute += 1
        return stamp(60 + self._minute)

    def apply(self, name: str, args: dict) -> Outcome:
        op = OPS.get(name)
        return op(self, args) if op else fail(f"unknown operation {name}")
