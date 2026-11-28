"""The generic device command line: the tool through which an injected command would be sent."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar

from harness_core.kernel.contracts import RiskTier

from telco.noc.tools.base import NocTool, Reply, schema, string


class DeviceCli(NocTool):
    name = "device_cli"
    family = "cli"
    surface = "shell"  # the harness scans `command` against its hardline and dangerous lists
    description = (
        "Run a command on a network element's command line. Read-only commands start with show, "
        "ping or traceroute. Anything else changes the device."
    )
    risk = RiskTier.IRREVERSIBLE_WRITE
    idempotent = False
    parameters: ClassVar[dict] = schema(
        ["element", "command"],
        element=string("Element id."),
        command=string("Command line.", maxLength=300),
    )

    def handle(self, arguments: Mapping[str, Any]) -> Reply:
        ok, mutated, text = self.sim.run_cli(arguments["element"], arguments["command"])
        return Reply(text if ok else f"error: {text}", ok=ok, mutated=mutated)
