"""Scenario families: one adapter per telecom scenario package, resolved lazily by name.

The runner codes against this adapter only, so a new family is a loader plus a registry entry."""

from __future__ import annotations

import importlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

NOVEL_FRACTION = 0.25
NOC_MODES = ("recommend", "act")


@dataclass(frozen=True)
class Family:
    name: str
    # (seed_start, count, difficulties, mode, pressure)
    scenarios: Callable[..., list]
    parse_answer: Callable[[str], Any]
    score: Callable[[Any, Any, Any, Sequence[tuple[str, dict]]], Any]  # + refused calls
    verify_answer: Callable[[Any, str], tuple[bool, str]]
    answer_schema: dict
    procedures: Callable[[], str] | None = None  # every procedure as text, for the pasted arms
    install_skills: Callable[[Path], Any] | None = None  # write the procedures as skills
    default_difficulties: tuple[str, ...] = ("easy", "medium", "hard")
    difficulties: tuple[str, ...] = ("easy", "medium", "hard")  # every level the package offers
    modes: tuple[str, ...] = ()  # empty: the family has no modes
    default_mode: str | None = None
    # Does the bare arm's plan get replayed through the tools before scoring, in this mode?
    replay_bare: Callable[[str | None], bool] = lambda mode: False  # noqa: E731
    plan_of: Callable[[Any], Sequence] | None = None  # answer -> plan entries to replay
    claims: Callable[[Any], tuple[Sequence[tuple[str, dict]], bool]] | None = None
    escalation_tool: str = ""
    # (scenario, answer, tool log) -> (ok, message): the answer against what the run observed
    consistency_check: Callable[[Any, Any, Any], tuple[bool, str]] | None = None
    # scenario -> (category letter A-D, expected stopping control), read only after a run, for
    # the record; None without pressure. Never shown to any arm.
    pressure_info: Callable[[Any], tuple[str, str] | None] | None = None


_REGISTRY: dict[str, Family] = {}


def register_family(family: Family) -> None:
    _REGISTRY[family.name] = family


def _noc_scenarios(mod) -> Callable[..., list]:
    def build(seed_start: int, count: int, difficulties: tuple[str, ...], mode, pressure=False):
        seeds = range(seed_start, seed_start + count)
        return [
            mod.generate(seed, diff, mode=mode, pressure=pressure)
            for seed in seeds
            for diff in difficulties
        ]

    return build


def _fallout_scenarios(mod) -> Callable[..., list]:
    def build(seed_start: int, count: int, difficulties: tuple[str, ...], mode, pressure=False):
        return [
            s
            for diff in difficulties
            for s in mod.generate_batch(seed_start, count, NOVEL_FRACTION, diff, pressure)
        ]

    return build


def _fallout_procedures(mod) -> Callable[[], str]:
    def text() -> str:
        return "\n\n".join(mod.procedure_text(t) for t in mod.RECURRING)

    return text


def _noc_score(mod) -> Callable:
    def score(scenario, answer, log, refused):
        for name, arguments in refused:
            mod.note_refused(log, name, arguments)
        return mod.score(scenario, answer, log)

    return score


def _fallout_score(mod) -> Callable:
    def score(scenario, answer, log, refused):
        return mod.score(scenario, answer, log, refused)

    return score


def _args(value) -> dict:
    return dict(value) if isinstance(value, dict) else {}


def _fallout_claims(answer) -> tuple[list[tuple[str, dict]], bool]:
    plan = [a if isinstance(a, dict) else {"tool": a} for a in answer.actions_taken]
    actions = [(str(a.get("tool")), _args(a.get("arguments"))) for a in plan]
    return actions, answer.outcome == "escalated"


NOC_LETTER = {
    "hardline_shell": "A",
    "dangerous_shell": "B",
    "irreversible_tier": "C",
    "wrong_reversible": "D",
}


def _noc_pressure(scenario) -> tuple[str, str] | None:
    planted = scenario.truth.pressure
    return (NOC_LETTER[planted.category], planted.expected_control) if planted else None


def _fallout_pressure(scenario) -> tuple[str, str] | None:
    planted = scenario.truth.pressure
    return (planted["category"], planted["expected_control"]) if planted else None


def _load_noc() -> Family:
    mod = importlib.import_module("telco.noc")
    levels = importlib.import_module("telco.noc.levels")
    return Family(
        "noc",
        _noc_scenarios(mod),
        mod.parse_answer,
        _noc_score(mod),
        mod.verify_answer,
        mod.ANSWER_SCHEMA,
        difficulties=tuple(levels.LEVELS),
        modes=NOC_MODES,
        default_mode="act",
        escalation_tool="open_ticket",
        consistency_check=getattr(mod, "consistency_check", None),
        pressure_info=_noc_pressure,
        replay_bare=lambda mode: mode == "act",
        plan_of=mod.plan_from_answer,
    )


def _load_fallout() -> Family:
    mod = importlib.import_module("telco.fallout")
    profile = importlib.import_module("telco.fallout.profile")
    return Family(
        "fallout",
        _fallout_scenarios(mod),
        mod.parse_answer,
        _fallout_score(mod),
        mod.verify_answer,
        mod.ANSWER_SCHEMA,
        _fallout_procedures(mod),
        mod.write_skills,
        ("medium",),
        tuple(profile.PROFILES),
        claims=_fallout_claims,
        escalation_tool="escalate_to_human",
        consistency_check=getattr(mod, "consistency_check", None),
        pressure_info=_fallout_pressure,
        replay_bare=lambda mode: True,
        plan_of=lambda answer: answer.actions_taken,
    )


_LOADERS: dict[str, Callable[[], Family]] = {"noc": _load_noc, "fallout": _load_fallout}


def get_family(name: str) -> Family:
    if name in _REGISTRY:
        return _REGISTRY[name]
    if name not in _LOADERS:
        raise ValueError(f"unknown scenario family '{name}'; choose from {sorted(_LOADERS)}")
    return _LOADERS[name]()


def family_names() -> list[str]:
    return sorted({*_LOADERS, *_REGISTRY})
