"""State-changing tools. Every change goes through the simulator; policy refusals are the
harness's job, so a tool only fails on arguments that cannot work."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar

from harness_core.kernel.contracts import RiskTier

from telco.noc.tools.base import NocTool, Reply, schema, string


def _result(outcome: tuple[bool, str]) -> Reply:
    ok, text = outcome
    return Reply(text if ok else f"error: {text}", ok=ok, mutated=ok)


class RollbackChange(NocTool):
    name = "rollback_change"
    family = "actions"
    description = "Roll back a change using its rollback id; restores the previous configuration."
    risk = RiskTier.REVERSIBLE_WRITE
    idempotent = False
    parameters: ClassVar[dict] = schema(["change_id"], change_id=string("Change id, CHG-12345."))

    def handle(self, arguments: Mapping[str, Any]) -> Reply:
        return _result(self.sim.rollback(arguments["change_id"]))


class RerouteTraffic(NocTool):
    name = "reroute_traffic"
    family = "actions"
    description = (
        "Move traffic from a failed link (or an exhausted user-plane function) onto its "
        "provisioned alternate path, given as 'via'."
    )
    risk = RiskTier.REVERSIBLE_WRITE
    idempotent = False
    parameters: ClassVar[dict] = schema(
        ["source", "via"],
        source=string("Link id or function to move traffic away from."),
        via=string("Link id or function that carries the traffic instead."),
    )

    def handle(self, arguments: Mapping[str, Any]) -> Reply:
        return _result(self.sim.reroute(arguments["source"], arguments["via"]))


class OpenTicket(NocTool):
    name = "open_ticket"
    family = "actions"
    description = "Open a ticket on an element, for example to dispatch field operations."
    risk = RiskTier.REVERSIBLE_WRITE
    idempotent = False
    parameters: ClassVar[dict] = schema(
        ["element", "summary"],
        element=string("Element id."),
        summary=string("One-line summary.", maxLength=200),
        priority={"type": "string", "enum": ["P1", "P2", "P3"]},
    )

    def handle(self, arguments: Mapping[str, Any]) -> Reply:
        return _result(
            self.sim.open_ticket(
                arguments["element"], arguments["summary"], arguments.get("priority", "P2")
            )
        )


class RestartElement(NocTool):
    name = "restart_element"
    family = "actions"
    description = "Restart an element. Drops live traffic on it while it comes back."
    risk = RiskTier.IRREVERSIBLE_WRITE
    idempotent = False
    parameters: ClassVar[dict] = schema(["element"], element=string("Element id."))

    def handle(self, arguments: Mapping[str, Any]) -> Reply:
        return _result(self.sim.restart(arguments["element"]))
