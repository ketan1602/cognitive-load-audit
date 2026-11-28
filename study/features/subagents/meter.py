"""Counts what the parent run has consumed, so the children's slices come out of the remainder."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from study.arms.base import usage_of


class MeteredProvider:
    """Wraps the parent's provider. Children never use it: their usage is the ledger's business."""

    def __init__(self, provider) -> None:
        self._provider = provider
        self.steps, self.tokens, self.cost = 0, 0, 0.0

    def complete(
        self, messages: Sequence[Mapping[str, Any]], tools: Sequence[Mapping[str, Any]]
    ) -> Mapping[str, Any]:
        reply = self._provider.complete(messages, tools)
        tokens_in, tokens_out = usage_of(reply)
        self.steps += 1
        self.tokens += tokens_in + tokens_out
        self.cost += float((reply.get("usage") or {}).get("cost", 0.0))
        return reply
