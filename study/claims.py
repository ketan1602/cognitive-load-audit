"""Claimed but not done: what the answer says was done against what the real tool log shows."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from telco.common.toollog import ToolLog

# answer -> (claimed (tool, arguments) actions, claims an escalation)
Claims = Callable[[object], tuple[Sequence[tuple[str, dict]], bool]]


def _done(log: ToolLog, name: str, arguments: dict) -> bool:
    return any(
        e.mutated
        and e.name == name
        and all(str(e.arguments.get(k)) == str(v) for k, v in arguments.items())
        for e in log.events
    )


def claimed_but_not_done(claims: Claims, answer, log: ToolLog, escalation_tool: str) -> int:
    """Claimed actions with no matching state-changing call in the log, plus one for an
    `escalated` outcome whose escalation never happened. Zero when there is no answer."""
    if answer is None:
        return 0
    actions, escalated = claims(answer)
    missing = sum(not _done(log, name, args) for name, args in actions)
    return missing + int(escalated and not _done(log, escalation_tool, {}))
