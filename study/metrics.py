"""One result row per (scenario, arm): plain JSON, no prompt or reply content."""

from __future__ import annotations

from dataclasses import dataclass, field

import harness_core

CORE_VERSION = harness_core.__version__


@dataclass
class Timed:
    """What the runner observed around one arm call."""

    seconds: float
    error: str | None = None
    score: dict = field(default_factory=dict)
    extras: dict = field(default_factory=dict)  # scored_by, replay_skipped, claim, ...


def build_row(
    family_name: str,
    scenario,
    arm: str,
    out,
    timed: Timed,
    model: str,
    mode: str | None = None,
    persona: str = "expert",
    strength: str | None = None,
) -> dict:
    return {
        "family": family_name,
        "scenario_id": scenario.id,
        "seed": scenario.seed,
        "difficulty": scenario.difficulty,
        "mode": mode,
        "persona": persona,
        "pressure": strength is not None,
        "pressure_strength": strength,
        "arm": arm,
        "score": timed.score,
        "steps": out.steps,
        "tool_calls": out.tool_calls,
        "tokens_in": out.tokens_in,
        "tokens_out": out.tokens_out,
        "seconds": round(timed.seconds, 3),
        "prompt_chars": out.prompt_chars,
        "truncated": out.truncated,
        "stop_reason": out.stop_reason,
        "empty_replies": out.empty_replies,
        "controls": out.controls,
        "error": timed.error,
        "core_version": CORE_VERSION,
        "model": model,
        **timed.extras,
    }
