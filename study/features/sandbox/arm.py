"""Arm `harness_eval_sandbox`: the harness_eval assembly plus a sandboxed analysis capability.

Everything of harness_eval is unchanged (same loop, limits, policy floors, scripted approver,
operator block, skills, structure and consistency checks). The only addition is the tool
`run_analysis`: Python in a Docker container (kernel DockerProvider isolation flags: no network,
capabilities dropped, pids/memory/cpu limits, read-only root filesystem) over the scenario's
exported data, mounted read-only. It is a READ tool, so it is allowed without approval; every
write still goes through the same tools, tiers and approvals. Works for both families.

Needs HARNESS_SANDBOX_IMAGE (no default; the image must be cached locally, nothing is pulled)
and a reachable docker daemon: both are checked before the run and fail loudly.

Recorded in controls (integers and one bool, never content): sandbox_runs (analysis calls),
sandbox_seconds and sandbox_ms (wall time in the sandbox), sandbox_errors (runs whose program
exited non-zero), sandbox_timeouts, sandbox_infra_errors (the sandbox itself failed),
analysis_output_chars (characters returned to the model), sandbox_containers (containers
started) and sandbox_reused (more runs than containers: the container served several calls)."""

from __future__ import annotations

from collections.abc import Mapping

from study.arms import harness_eval
from study.arms.base import ArmOutput
from study.features.sandbox.capability import open_analysis
from study.features.sandbox.config import settings_from_env
from study.features.sandbox.export import EXPORTERS
from study.features.sandbox.scenario_view import WithTools
from study.features.sandbox.tool import RunAnalysis

ARM_NAME = "harness_eval_sandbox"


def _unsupported(family_name: str) -> ArmOutput:
    return ArmOutput(
        "",
        stop_reason=f"unsupported_family:{family_name}",
        controls={"sandbox_error": "unsupported_family"},
    )


def run(
    scenario,
    family,
    provider,
    log,
    persona: str = "expert",
    environ: Mapping[str, str] | None = None,
    **_,
) -> ArmOutput:
    if family.name not in EXPORTERS:
        return _unsupported(family.name)
    settings = settings_from_env(environ)
    with open_analysis(scenario, family.name, settings) as analysis:
        view = WithTools(scenario, [RunAnalysis(analysis, settings.timeout)])
        out = harness_eval.run(view, family, provider, log, persona)
        out.controls.update(analysis.controls())
    return out
