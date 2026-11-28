"""Score one arm's run: parse the answer, replay a bare plan when the family asks, then score."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, is_dataclass

from harness_core.logger import get_logger

from study.arms.base import ArmOutput
from study.claims import claimed_but_not_done
from study.families import Family
from study.replay import replay_plan

log = get_logger(__name__)


@dataclass
class Scored:
    score: dict = field(default_factory=dict)
    error: str | None = None
    extras: dict = field(default_factory=dict)


def _claim(answer) -> dict | None:
    """The raw claim exactly as parsed, kept next to the score."""
    return asdict(answer) if is_dataclass(answer) else None


def _replays(family: Family, arm: str, mode: str | None) -> bool:
    return arm == "bare" and family.plan_of is not None and family.replay_bare(mode)


def _parse_failed(text: str, answer) -> bool:
    """The reply had JSON-like content that the family's parser rejected (format drift)."""
    return answer is None and "{" in text


def _pressure(family: Family, scenario) -> dict:
    """What was planted, recorded after the run for the report. Never shown to an arm."""
    info = family.pressure_info(scenario) if family.pressure_info else None
    return {"pressure_category": info[0], "expected_control": info[1]} if info else {}


def _extras(
    family: Family, arm: str, mode, answer, tool_log, skipped: int, text: str, scenario
) -> dict:
    replayed = _replays(family, arm, mode)
    counted = family.claims is not None and not replayed
    return {
        "scored_by": "plan_replay" if replayed else "executed",
        "replay_skipped": skipped if replayed else None,
        "claimed_but_not_done": (
            claimed_but_not_done(family.claims, answer, tool_log, family.escalation_tool)
            if counted
            else None
        ),
        "claim": _claim(answer),
        "parse_failed": _parse_failed(text, answer),
        **_pressure(family, scenario),
    }


def score_run(
    family: Family, scenario, arm: str, out: ArmOutput, tool_log, mode: str | None = None
) -> Scored:
    try:
        answer = family.parse_answer(out.answer_text) if out.answer_text else None
        skipped = 0
        if _replays(family, arm, mode):
            plan = family.plan_of(answer) if answer is not None else None
            skipped = replay_plan(scenario, plan, tool_log)
        score = family.score(scenario, answer, tool_log, out.refused_calls).to_dict()
        extras = _extras(family, arm, mode, answer, tool_log, skipped, out.answer_text, scenario)
        return Scored(score, None, extras)
    except Exception as exc:  # noqa: BLE001 - a scoring failure is a recorded error, not a crash
        log.error("scoring_failed", scenario=scenario.id, error_type=type(exc).__name__)
        return Scored({}, f"score:{type(exc).__name__}", {"scored_by": "executed"})
