"""The scenario as the parent arm sees it: the same scenario plus the delegation tool.

Every attribute is forwarded, so the prompt, the family's answer checks and the scorers see the
original scenario; only `build_tools` differs. No scenario truth is read here."""

from __future__ import annotations

from study.features.subagents.delegate import DelegateInvestigation, Delegation


class DelegatingScenario:
    def __init__(self, inner, provider, meter) -> None:
        self._inner, self._provider, self._meter = inner, provider, meter
        self.delegation: Delegation | None = None

    def __getattr__(self, name: str):
        return getattr(self._inner, name)

    def build_tools(self, log) -> list:
        tools = self._inner.build_tools(log)
        self.delegation = Delegation(self._inner.world, tools, log, self._provider, self._meter)
        return [*tools, DelegateInvestigation(self.delegation)]
