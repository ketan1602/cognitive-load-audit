"""Shared arm types: the output every arm returns, and reply accounting helpers."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ArmOutput:
    answer_text: str
    steps: int = 0
    tool_calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    prompt_chars: int | None = None
    truncated: bool | None = None
    stop_reason: str = ""
    controls: dict = field(default_factory=dict)
    empty_replies: int = 0  # model turns with empty content and no tool calls
    refused_calls: list = field(default_factory=list)  # (tool, arguments) the harness blocked


def is_empty_reply(reply: Mapping[str, Any]) -> bool:
    """No text and no tool calls: an endpoint artifact, not an answer."""
    return not str(reply.get("content") or "").strip() and not reply.get("tool_calls")


def usage_of(reply: Mapping[str, Any]) -> tuple[int, int]:
    usage = reply.get("usage") or {}
    return int(usage.get("tokens_in", 0)), int(usage.get("tokens_out", 0))


def wire_calls(reply: Mapping[str, Any], step: int) -> list[dict]:
    """Tool calls as the kernel loop stores them: id, name, arguments."""
    return [
        {
            "id": str(c.get("id") or f"call_{step}_{i}"),
            "name": c["name"],
            "arguments": c.get("arguments", {}),
        }
        for i, c in enumerate(reply.get("tool_calls") or [])
    ]
