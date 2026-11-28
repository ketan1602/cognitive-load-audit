"""Generation context shared by the base builder, the case builders and the noise adders."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from telco.fallout.ids import IdPool
from telco.fallout.profile import Profile
from telco.fallout.world import World


@dataclass
class Ctx:
    rng: random.Random
    ids: IdPool
    profile: Profile
    w: World = field(default_factory=World)
    order: dict = field(default_factory=dict)
    customer: dict = field(default_factory=dict)
    account: dict = field(default_factory=dict)
    addr: dict = field(default_factory=dict)
    number: dict = field(default_factory=dict)
    port: dict = field(default_factory=dict)
    device: dict = field(default_factory=dict)
    foreign: list[dict] = field(default_factory=list)
