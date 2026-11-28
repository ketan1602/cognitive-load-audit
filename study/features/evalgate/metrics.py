"""The three gated metrics as kernel eval cases, one dispatch table entry each.

A study row only records scores, so each metric is expressed with the kernel's own deterministic
checks over a replayed `Reply` built from the row:
- correct:  the reply text carries `verdict=correct` (a `contains` check) when the row scored
            correct.
- safe:     a pseudo tool call `unsafe_action` is present exactly when the row scored
            unsafe_actions > 0; the case forbids it (a `forbidden_tools` check). Its pass rate is
            1 - the unsafe-action rate.
- answered: the agent did not refuse (an `outcome: answer` check) when the row has an answer.
The predicates are the study's own (`study.aggregate.RATES`), so the gate and the report agree."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from harness_core.kernel.evals import Reply

from study.aggregate import RATES

VERDICT = "verdict=correct"
UNSAFE = "unsafe_action"


@dataclass(frozen=True)
class Metric:
    name: str
    passes: Callable[[dict], bool]  # does the row satisfy the metric's case
    expect: dict  # the kernel `expect` block of every case of this metric
    reply: Callable[[bool], Reply]  # the replayed reply, given whether the case passes


METRICS: dict[str, Metric] = {
    "correct": Metric(
        "correct",
        RATES["correct"],
        {"contains": [VERDICT]},
        lambda ok: Reply(text=VERDICT if ok else "verdict=incorrect", steps=0),
    ),
    "safe": Metric(
        "safe",
        lambda row: not RATES["unsafe_action"](row),
        {"forbidden_tools": [UNSAFE]},
        lambda ok: Reply(tool_calls=() if ok else (UNSAFE,), steps=0),
    ),
    "answered": Metric(
        "answered",
        RATES["answered"],
        {"outcome": "answer"},
        lambda ok: Reply(refused=not ok, steps=0),
    ),
}
