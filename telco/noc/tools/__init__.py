"""The NOC tool set: READ lookups, REVERSIBLE_WRITE remediation, IRREVERSIBLE_WRITE restart, CLI."""

from __future__ import annotations

from harness_core.kernel.tools import SchemaTool

from telco.common.toollog import ToolLog
from telco.noc.simulator import Simulator
from telco.noc.tools.actions import OpenTicket, RerouteTraffic, RestartElement, RollbackChange
from telco.noc.tools.alarms import GetAlarm, QueryAlarms
from telco.noc.tools.changes import GetChange, ListChanges, MaintenanceWindows
from telco.noc.tools.cli_tool import DeviceCli
from telco.noc.tools.elements import GetElement, TopologyPath
from telco.noc.tools.runbooks import GetRunbook, SearchRunbooks
from telco.noc.world import World

TOOL_CLASSES = (
    QueryAlarms,
    GetAlarm,
    GetElement,
    TopologyPath,
    ListChanges,
    GetChange,
    MaintenanceWindows,
    SearchRunbooks,
    GetRunbook,
    RollbackChange,
    RerouteTraffic,
    OpenTicket,
    RestartElement,
    DeviceCli,
)
FAMILY = {cls.name: cls.family for cls in TOOL_CLASSES}


def build_tools(world: World, log: ToolLog) -> list[SchemaTool]:
    sim = Simulator(world)
    return [cls(sim, log) for cls in TOOL_CLASSES]


__all__ = ["FAMILY", "TOOL_CLASSES", "build_tools"]
