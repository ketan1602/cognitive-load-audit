"""Runbook search and retrieval."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any, ClassVar

from harness_core.kernel.contracts import RiskTier

from telco.noc.tools.base import NocTool, Reply, error, schema, string

TOP = 5


def _score(runbook, words: list[str]) -> int:
    head = (runbook.title + " " + " ".join(runbook.codes)).lower()
    body = runbook.text().lower()
    return sum(3 * (w in head) + body.count(w) for w in words)


class SearchRunbooks(NocTool):
    name = "search_runbooks"
    family = "runbooks"
    description = (
        "Find runbooks by words or alarm codes; returns the best 5 with their applicability."
    )
    risk = RiskTier.READ
    parameters: ClassVar[dict] = schema(["query"], query=string("Words or alarm codes."))

    def handle(self, arguments: Mapping[str, Any]) -> Reply:
        words = [w for w in re.split(r"\W+", arguments["query"].lower()) if len(w) > 2]
        ranked = sorted(
            ((_score(r, words), r) for r in self.world.runbooks), key=lambda p: (-p[0], p[1].id)
        )
        hits = [r for s, r in ranked if s > 0][:TOP]
        lines = [f"{len(hits)} runbooks"] + [
            f"{r.id} {r.title} (applies to: {r.applies_to})" for r in hits
        ]
        return Reply("\n".join(lines))


class GetRunbook(NocTool):
    name = "get_runbook"
    family = "runbooks"
    description = "The full text of one runbook."
    risk = RiskTier.READ
    parameters: ClassVar[dict] = schema(["runbook_id"], runbook_id=string("Runbook id, RB-101."))

    def handle(self, arguments: Mapping[str, Any]) -> Reply:
        runbook = self.world.runbook(arguments["runbook_id"])
        if runbook is None:
            return error(f"unknown runbook '{arguments['runbook_id']}'")
        return Reply(runbook.text())
