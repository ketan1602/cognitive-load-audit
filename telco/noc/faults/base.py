"""What a fault module receives and what it hands back."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime

from telco.noc.factory import AlarmBuilder
from telco.noc.levels import Level
from telco.noc.records import Change, Element, Fix


@dataclass
class Ctx:
    rng: random.Random
    elements: dict[str, Element]
    t0: datetime
    level: Level
    builder: AlarmBuilder
    used_ids: set[int] = field(default_factory=set)

    def new_number(self) -> int:
        while (n := self.rng.randint(10000, 99999)) in self.used_ids:
            continue
        self.used_ids.add(n)
        return n

    def change_id(self) -> str:
        return f"CHG-{self.new_number():05d}"

    def rollback_id(self) -> str:
        return f"RBK-{self.new_number():05d}"


@dataclass
class FaultPlan:
    variant: str
    type: str
    element: str
    fix: Fix | None
    region: str  # region code, or CORE
    affected: list[str]  # sites hit by the storm
    changes: list[Change] = field(default_factory=list)
    required_changes: list[str] = field(default_factory=list)
    decoys: list[str] = field(default_factory=list)
    decoy_change: str = ""  # the recent change that is not the cause (set by generate)
