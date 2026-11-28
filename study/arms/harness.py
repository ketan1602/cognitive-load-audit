"""Arm 3, harness: the kernel loop with the controls the harness provides.

Kernel pieces used: build_loop (TierPolicy plus the built-in hardline and dangerous floors),
Limits and the default StuckDetector, InMemoryApprovals driven by run_interactive with the
scripted approver, VerifyGate as the answer check, tool results wrapped as untrusted data (the
loop does this), SkillIndex/LoadSkill/ReadSkillResource for the fallout procedures, and
InMemoryTelemetry for the trace summary.

Not used: compaction (runs are short), checkpoints and resume-from-crash (nothing to recover),
file-backed approvals (no human, no restart), subagents, memory. The provider's final-check seam is
not used because it only repairs malformed JSON once; the verify gate checks the answer against
the data and sends the failure back under a retry cap, which is the control under test."""

from __future__ import annotations

import tempfile
from pathlib import Path

from harness_core.kernel.approvals import InMemoryApprovals
from harness_core.kernel.contracts import RiskTier
from harness_core.kernel.loop import Limits, StuckDetector, VerifyGate, build_loop, run_interactive
from harness_core.kernel.tools import ToolRegistry
from harness_core.kernel.trace.memory import InMemoryTelemetry

from study.approver import ScriptedApprover
from study.arms.base import ArmOutput
from study.arms.harness_parts import AnswerCheck, ReplyTap, skill_tools
from study.arms.harness_trace import requested_calls, summarize
from study.arms.refusals import refused_calls
from study.prompt import build_prompt

APPROVER_ID = "scripted-approver"
VERIFY_RETRIES = 2
LIMITS = Limits(max_steps=30, max_cost=5.0, max_wall_seconds=900.0, max_tokens=1_000_000)


def _final_text(result) -> str:
    """The accepted answer: only a run that completed through the verify gate has one."""
    if not result.succeeded:
        return ""
    for message in reversed(result.messages):
        if message.get("role") == "assistant" and not message.get("tool_calls"):
            return str(message.get("content") or "")
    return ""


def _rules(tools: list) -> tuple[list[str], list[str]]:
    allow = [t.name for t in tools if t.risk is RiskTier.READ]
    return allow, [t.name for t in tools if t.risk is not RiskTier.READ]


def _run(
    scenario, family, provider, log, skills_dir: Path, persona: str, evaluator=None
) -> ArmOutput:
    built = build_prompt(scenario, family, persona=persona, operator_block=True)
    tools = [*scenario.build_tools(log), *skill_tools(family, skills_dir)]
    registry, telemetry, approvals = ToolRegistry(tools), InMemoryTelemetry(), InMemoryApprovals()
    tap, approver = ReplyTap(provider), ScriptedApprover()
    gate = (
        evaluator.gate(family, scenario, tap, log)
        if evaluator
        else VerifyGate(AnswerCheck(family, scenario, tap), ["check-answer"], VERIFY_RETRIES)
    )
    allow, ask = _rules(tools)
    loop = build_loop(
        tap, registry, telemetry, allow=allow, ask=ask, approvals=approvals,
        limits=LIMITS, stuck=StuckDetector(), verify=gate,
    )  # fmt: skip
    result = run_interactive(
        loop, built.text, approver, approvals, APPROVER_ID, tools=registry, telemetry=telemetry
    )
    controls = {
        **summarize(telemetry, result, approver),
        **(evaluator.controls() if evaluator else {}),
    }
    return ArmOutput(
        _final_text(result),
        steps=result.steps,
        tool_calls=requested_calls(telemetry),
        tokens_in=result.tokens_in,
        tokens_out=result.tokens_out,
        prompt_chars=len(built.text),
        stop_reason=result.stop_reason,
        controls=controls,
        empty_replies=tap.empty_replies,
        refused_calls=refused_calls(result.messages),
    )


def run(scenario, family, provider, log, persona: str = "expert", evaluator=None, **_) -> ArmOutput:
    with tempfile.TemporaryDirectory(prefix="study-skills-") as directory:
        return _run(scenario, family, provider, log, Path(directory), persona, evaluator)
