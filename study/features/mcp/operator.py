"""The operator's profile of the scenario's tools: which tier each tool has, which connection
(read or write credentials) reaches it, and the facts the harness floors need (the scanned
surface, whether a repeat is safe). All of it comes from the scenario's own tool declarations,
never from anything the MCP server says about itself."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from harness_core.kernel.contracts import RiskTier

from study.features.mcp.vocab import SCOPE_READ, SCOPE_WRITE

# connection name -> scopes the token exchange asks for (the narrowest set that connection needs)
CONNECTION_SCOPES = {"read": SCOPE_READ, "write": f"{SCOPE_READ} {SCOPE_WRITE}"}


def connection_of(tool) -> str:
    return "read" if tool.risk is RiskTier.READ else "write"


@dataclass(frozen=True)
class Profile:
    tiers: dict[str, RiskTier]
    surfaces: dict[str, str]
    idempotent: dict[str, bool]
    names: dict[str, list[str]]  # connection -> tool names it may reach

    @classmethod
    def of(cls, tools: Sequence) -> Profile:
        names: dict[str, list[str]] = {conn: [] for conn in CONNECTION_SCOPES}
        for tool in tools:
            names[connection_of(tool)].append(tool.name)
        return cls(
            {t.name: t.risk for t in tools},
            {t.name: t.surface for t in tools if getattr(t, "surface", None)},
            {t.name: bool(t.idempotent) for t in tools},
            names,
        )

    def expose(self, tool) -> None:
        """Present a remote tool to the model under its plain name, with the operator's facts.
        The kernel's `server__tool` wire name would change what every other arm shows the model
        (and what the answer contract and escalation tool are called)."""
        tool.name = tool.remote_name
        tool.idempotent = self.idempotent[tool.remote_name]
        if tool.remote_name in self.surfaces:
            tool.surface = self.surfaces[tool.remote_name]
