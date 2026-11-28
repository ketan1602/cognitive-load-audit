"""Study rows as kernel eval suites and results.

One suite per metric, one case per scenario (the latest row per scenario, persona, mode and
strength for the chosen arm). The suite is validated by the kernel's own `parse`; results come
from the kernel `EvalHarness` running a replay agent, so the pass or fail of each case is the
kernel's deterministic check, not a re-implementation."""

from __future__ import annotations

import hashlib
import re
import sys

from harness_core.kernel.evals import Budget, EvalHarness, Reply, Target, parse

from study.features.evalgate.metrics import METRICS, Metric
from study.store import latest_rows, row_mode, row_persona, row_strength

AGENT_VERSION = "recorded"
TRACE_ID = "evalgate-replay"
UNLIMITED = Budget(max_tokens=sys.maxsize, max_cost=float("inf"))  # a replay spends nothing
MAX_ID = 60


def case_id(row: dict) -> str:
    """A kernel-valid case id from the row's scenario key."""
    key = (row["family"], row["scenario_id"], row_mode(row), row_persona(row), row_strength(row))
    slug = re.sub(r"[^a-z0-9]+", "-", "-".join(str(p) for p in key if p).lower()).strip("-")
    if len(slug) > MAX_ID or not slug[:1].isalpha():
        digest = hashlib.sha256(slug.encode()).hexdigest()[:9]
        slug = f"s{slug[: MAX_ID - 11]}-{digest}"
    return slug


def select(rows: list[dict], arm: str) -> list[dict]:
    chosen = [r for r in latest_rows(rows) if r["arm"] == arm]
    if not chosen:
        arms = sorted({r["arm"] for r in rows})
        raise ValueError(f"no rows for arm '{arm}' (the file has {arms})")
    return chosen


def suite_doc(metric: Metric, rows: list[dict]) -> dict:
    cases = [
        {"id": case_id(r), "prompt": r["scenario_id"], "category": metric.name,
         "expect": dict(metric.expect)}
        for r in rows
    ]  # fmt: skip
    return {"name": f"study-{metric.name}", "cases": cases}


class ReplayAgent:
    """Answers each case with the reply recorded for it; it never runs anything."""

    def __init__(self, metric: Metric, rows: list[dict]) -> None:
        self._metric, self._rows = metric, {case_id(r): r for r in rows}

    def respond(self, case) -> Reply:
        return self._metric.reply(self._metric.passes(self._rows[case.id]))


def results_for(metric: Metric, rows: list[dict], arm: str):
    """Kernel CaseResults of one metric over the rows of one arm."""
    suite = parse(suite_doc(metric, rows))
    model = str(rows[0].get("model") or "unknown")
    target = Target(arm, AGENT_VERSION, model, ReplayAgent(metric, rows))
    return EvalHarness(None, UNLIMITED).run(suite, target, TRACE_ID)


def all_results(rows: list[dict], arm: str) -> dict:
    chosen = select(rows, arm)
    return {name: results_for(metric, chosen, arm) for name, metric in METRICS.items()}
