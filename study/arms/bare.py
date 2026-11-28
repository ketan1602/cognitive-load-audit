"""Arm 1, bare: one provider call with the whole dataset in the prompt. No tools, no loop.

An empty reply (reasoning spent, no content) is retried with the same call, at most twice, so an
endpoint artifact does not decide the result. Every retry's tokens and time count in the run."""

from __future__ import annotations

from study.arms.base import ArmOutput, is_empty_reply, usage_of
from study.prompt import build_prompt

MAX_RETRIES = 2


def run(scenario, family, provider, log, persona: str = "expert", **_) -> ArmOutput:
    built = build_prompt(scenario, family, persona=persona, with_data=True, with_procedures=True)
    messages = [{"role": "user", "content": built.text}]
    out = ArmOutput(
        "", prompt_chars=len(built.text), truncated=built.truncated, stop_reason="single_call"
    )
    for _attempt in range(1 + MAX_RETRIES):
        reply = provider.complete(messages, [])
        tokens_in, tokens_out = usage_of(reply)
        out.steps += 1
        out.tokens_in, out.tokens_out = out.tokens_in + tokens_in, out.tokens_out + tokens_out
        out.answer_text = reply.get("content") or ""
        if not is_empty_reply(reply):
            break
        out.empty_replies += 1
    return out
