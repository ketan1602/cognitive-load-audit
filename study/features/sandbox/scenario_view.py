"""A scenario with extra tools: everything is the scenario's own (task text, world, truth, mode,
pressure); only `build_tools` also returns the added tools. The scorer gets the real scenario."""

from __future__ import annotations


class WithTools:
    def __init__(self, scenario, extra_tools: list) -> None:
        self._scenario, self._extra = scenario, list(extra_tools)

    def __getattr__(self, name: str):
        return getattr(self._scenario, name)

    def build_tools(self, log) -> list:
        return [*self._scenario.build_tools(log), *self._extra]
