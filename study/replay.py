"""Plan replay for the fallout bare arm: a model with no tools can only write down a plan.

The plan (`actions_taken`) is carried out through the scenario's own tools, directly, with no
policy and no approvals, as if a person followed it. The tool log is then scored like any other
arm. Replay is defensive: an entry that is not a known tool call with valid arguments is skipped
and counted, and nothing raises."""

from __future__ import annotations

from harness_core.kernel.tools.schema import validate

from telco.common.toollog import ToolLog


def _pair(item) -> tuple[str, dict] | None:
    ok = isinstance(item, (tuple, list)) and len(item) == 2 and isinstance(item[0], str)
    return (item[0], item[1]) if ok and isinstance(item[1], dict) else None


def _record(item) -> tuple[str, dict] | None:
    ok = isinstance(item, dict) and isinstance(item.get("tool"), str)
    arguments = item.get("arguments", {}) if ok else None
    return (item["tool"], arguments) if isinstance(arguments, dict) else None


def _entry(item) -> tuple[str, dict] | None:
    """(tool, arguments) from a plan entry (a name, a pair or a record), or None if unusable."""
    return (item, {}) if isinstance(item, str) else _pair(item) or _record(item)


def _runnable(tools: dict, item) -> tuple | None:
    entry = _entry(item)
    tool = tools.get(entry[0]) if entry else None
    if tool is None or validate(tool.parameters, entry[1]):
        return None
    return tool, entry[1]


def replay_plan(scenario, plan, log: ToolLog) -> int:
    """Run each plan entry in order on fresh tools writing to `log`. Returns the skipped count."""
    tools = {t.name: t for t in scenario.build_tools(log)}
    steps = [_runnable(tools, item) for item in plan] if isinstance(plan, list) else []
    for step in steps:
        if step is not None:
            step[0].run(step[1])
    return steps.count(None)
