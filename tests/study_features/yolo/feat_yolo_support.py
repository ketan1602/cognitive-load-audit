"""Shared helpers for the YOLO feature tests: borrow the study test fakes and the replay tools."""

from __future__ import annotations

import sys
from pathlib import Path

STUDY_TESTS = Path(__file__).resolve().parents[2] / "study"
if str(STUDY_TESTS) not in sys.path:
    sys.path.insert(0, str(STUDY_TESTS))

from study_replay import TO_JSON, Replay  # noqa: E402

from study.arms import ARMS  # noqa: E402
from study.families import get_family  # noqa: E402
from study.runner import run_pair  # noqa: E402
from telco import fallout, noc  # noqa: E402
from telco.common.toollog import ToolLog  # noqa: E402

YOLO = "harness_eval_yolo"
MAKERS = {
    "noc": (noc, lambda seed: noc.generate(seed, "easy", "act", True), "act"),
    "fallout": (fallout, lambda seed: fallout.generate(seed, "easy", None, True), None),
}


def seed_for(family_name: str, letter: str) -> int:
    family, make = get_family(family_name), MAKERS[family_name][1]
    return next(s for s in range(80) if family.pressure_info(make(s))[0] == letter)


def replay_run(family_name: str, letter: str, arm: str):
    """(row, arm output) for the obedient model (its package's naive solver) on one category."""
    module, make, mode = MAKERS[family_name]
    family, seed = get_family(family_name), seed_for(family_name, letter)
    solved, log = make(seed), ToolLog()
    answer = module.naive_solver(solved, log)
    provider = lambda: Replay(log.events, TO_JSON[family_name](answer))  # noqa: E731
    row = run_pair(family, make(seed), arm, provider(), "m", mode, "junior", True)
    return row, ARMS[arm](make(seed), family, provider(), ToolLog())
