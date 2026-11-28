"""Build the tool set for one simulator."""

from __future__ import annotations

from harness_core.kernel.tools import SchemaTool

from telco.common.toollog import ToolLog
from telco.fallout.sim import Simulator
from telco.fallout.tools.base import FalloutTool
from telco.fallout.tools.specs import SPECS, Spec


def _tool_class(spec: Spec) -> type[FalloutTool]:
    attrs = {
        "name": spec.name,
        "description": spec.description,
        "parameters": spec.parameters,
        "risk": spec.risk,
        "idempotent": spec.idempotent,
    }
    if spec.surface:  # the policy's hardline and dangerous lists scan this argument
        attrs["surface"] = spec.surface
    return type(spec.name.title().replace("_", ""), (FalloutTool,), attrs)


TOOL_CLASSES = [_tool_class(spec) for spec in SPECS]
WRITE_TOOLS = tuple(s.name for s in SPECS if s.risk.value != "read")


def build_tools(sim: Simulator, log: ToolLog) -> list[SchemaTool]:
    return [cls(sim, log) for cls in TOOL_CLASSES]
