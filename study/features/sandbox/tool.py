"""The `run_analysis` tool: Python in the sandbox over the exported data files."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar

from harness_core.kernel.contracts import RiskTier
from harness_core.kernel.tools import SchemaTool

from study.features.sandbox.capability import STDERR_CAP, STDOUT_CAP, SandboxAnalysis
from study.features.sandbox.provider import DATA_MOUNT

MAX_CODE_CHARS = 20_000
TEMPLATE = (
    "Run a Python 3 program (standard library only) in an isolated container with no network, "
    "to aggregate the full dataset instead of paging it. The data is read-only CSV (UTF-8, header "
    "row) in {mount}: {files}. Lists are joined with ';'. /workspace is writable scratch for the "
    "run. Print what you need: stdout is capped at {out} characters, stderr at {err}, and a run "
    "is stopped after {seconds:g} seconds. This tool changes nothing in the network or the "
    "orders; use the other tools for any change."
)


class RunAnalysis(SchemaTool):
    name = "run_analysis"
    risk = RiskTier.READ  # no side effect outside the container's own scratch space
    parameters: ClassVar[dict] = {
        "type": "object",
        "additionalProperties": False,
        "required": ["code"],
        "properties": {
            "code": {
                "type": "string",
                "minLength": 1,
                "maxLength": MAX_CODE_CHARS,
                "description": "Python 3 source to run with `python3 -c`.",
            }
        },
    }

    def __init__(self, analysis: SandboxAnalysis, timeout: float) -> None:
        super().__init__(max_output=STDOUT_CAP + STDERR_CAP + 500)  # the capability caps first
        self._analysis = analysis
        self.description = TEMPLATE.format(
            mount=DATA_MOUNT, files=analysis.files, out=STDOUT_CAP, err=STDERR_CAP, seconds=timeout
        )

    def execute(self, arguments: Mapping[str, Any]) -> str:
        return self._analysis.run(arguments["code"])
