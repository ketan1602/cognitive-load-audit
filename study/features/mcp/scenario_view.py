"""The scenario as the harness assembly sees it: everything delegated to the real scenario except
`build_tools`, which returns the tools reached through MCP. Scoring uses the real scenario."""

from __future__ import annotations


class ScenarioView:
    def __init__(self, scenario, tools: list) -> None:
        self._scenario, self._tools = scenario, tools

    def build_tools(self, _log) -> list:
        return list(self._tools)

    def __getattr__(self, name: str):
        if name.startswith("__") or name in ("_scenario", "_tools"):
            raise AttributeError(name)
        return getattr(self._scenario, name)
