"""The harness_eval assembly with memory added: the same loop, limits, policy, scripted approver,
operator block, persona, skills and in-loop domain eval as `study.arms.harness_eval`, plus the
kernel memory tools and the memory block appended to the task as untrusted data.

Memory tools are allowed by name because the application decides what runs unasked: they write
only into the run's own memory directory and a replace keeps a backup. Every other non-READ tool
still goes through the approver exactly as in the harness arms, and nothing in memory text can
change a policy decision."""

from __future__ import annotations

from pathlib import Path

from harness_core.kernel.approvals import InMemoryApprovals
from harness_core.kernel.loop import StuckDetector, build_loop, run_interactive
from harness_core.kernel.tools import ToolRegistry
from harness_core.kernel.trace.memory import InMemoryTelemetry

from study.approver import ScriptedApprover
from study.arms.base import ArmOutput
from study.arms.harness import APPROVER_ID, LIMITS, _final_text, _rules
from study.arms.harness_eval import Evaluator
from study.arms.harness_parts import ReplyTap, skill_tools
from study.arms.harness_trace import requested_calls, summarize
from study.arms.refusals import refused_calls
from study.features.memory.config import MemoryConfigError
from study.features.memory.counts import memory_controls
from study.features.memory.wiring import Memory
from study.personas.operator_block import block
from study.prompt import build_prompt


def with_note(text: str, family, note: str) -> str:
    """Append `note` to the operator block (the block the harness arm carries in every persona)."""
    if not note:
        return text
    marker = block(family)
    if marker not in text:
        raise MemoryConfigError("the operator block is missing from the prompt")
    return text.replace(marker, f"{marker}\n{note}", 1)


def run_with_memory(
    scenario, family, provider, log, memory: Memory, cond: str, skills_dir: Path,
    persona: str, limits=LIMITS, note: str = "",
):  # fmt: skip
    """One run; returns (ArmOutput, RunResult). The caller owns the memory directory."""
    built = build_prompt(scenario, family, persona=persona, operator_block=True)
    text, chars_in = memory.inject(with_note(built.text, family, note))
    kernel = memory.tools()
    tools = [*scenario.build_tools(log), *skill_tools(family, skills_dir), *kernel]
    registry, telemetry, approvals = ToolRegistry(tools), InMemoryTelemetry(), InMemoryApprovals()
    tap, approver, evaluator = ReplyTap(provider), ScriptedApprover(), Evaluator()
    allow, ask = _rules([t for t in tools if t not in kernel])
    loop = build_loop(
        tap, registry, telemetry, allow=[*allow, *(t.name for t in kernel)], ask=ask,
        approvals=approvals, limits=limits, stuck=StuckDetector(),
        verify=evaluator.gate(family, scenario, tap, log),
    )  # fmt: skip
    result = run_interactive(
        loop, text, approver, approvals, APPROVER_ID, tools=registry, telemetry=telemetry
    )
    controls = {
        **summarize(telemetry, result, approver),
        **evaluator.controls(),
        **memory_controls(result.messages, chars_in, cond),
    }
    out = ArmOutput(
        _final_text(result), steps=result.steps, tool_calls=requested_calls(telemetry),
        tokens_in=result.tokens_in, tokens_out=result.tokens_out, prompt_chars=len(text),
        stop_reason=result.stop_reason, controls=controls, empty_replies=tap.empty_replies,
        refused_calls=refused_calls(result.messages),
    )  # fmt: skip
    return out, result
