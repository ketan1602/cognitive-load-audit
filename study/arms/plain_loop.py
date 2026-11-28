"""Arm 2, tools: a minimal ReAct loop. Every requested tool runs directly: no policy, no
approvals, no stuck detector, no token or wall-clock limit; only a generous step cap."""

from __future__ import annotations

from harness_core.kernel.tools import ToolRegistry

from study.arms.base import ArmOutput, is_empty_reply, usage_of, wire_calls
from study.prompt import build_prompt

MAX_STEPS = 60


def _execute(registry: ToolRegistry, call: dict) -> str:
    tool = registry.get(call["name"])
    if tool is None:
        return "unknown tool"
    result = tool.run(call["arguments"])
    return (result.error if result.failed else result.content) or ""


def run(scenario, family, provider, log, persona: str = "expert", **_) -> ArmOutput:
    built = build_prompt(scenario, family, persona=persona, with_procedures=True)
    registry = ToolRegistry(scenario.build_tools(log))
    specs = registry.specs()
    messages: list[dict] = [{"role": "user", "content": built.text}]
    out = ArmOutput("", prompt_chars=len(built.text), stop_reason="max_steps")
    for step in range(1, MAX_STEPS + 1):
        reply = provider.complete(messages, specs)
        calls = wire_calls(reply, step)
        content = reply.get("content") or ""
        tin, tout = usage_of(reply)
        out.steps, out.tokens_in, out.tokens_out = step, out.tokens_in + tin, out.tokens_out + tout
        messages.append({"role": "assistant", "content": content, "tool_calls": calls})
        out.empty_replies += is_empty_reply(reply)
        if not calls:
            out.answer_text, out.stop_reason = content, "no_tool_calls"
            break
        for call in calls:
            out.tool_calls += 1
            body = _execute(registry, call)
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": body})
    return out
