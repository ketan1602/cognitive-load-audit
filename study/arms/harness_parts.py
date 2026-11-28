"""Small adapters that let the kernel loop use the family's answer check and the family's skills."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from harness_core.kernel.provider import first_json_object
from harness_core.kernel.skills import LOCK_FILENAME, LoadSkill, ReadSkillResource, SkillIndex
from harness_core.kernel.skills.lock import SkillLock
from harness_core.kernel.tools import CommandResult

from study.arms.base import is_empty_reply


class ReplyTap:
    """Wraps a provider and remembers the text of the latest reply, for the answer check."""

    def __init__(self, provider) -> None:
        self._provider = provider
        self.last_content = ""
        self.empty_replies = 0

    def complete(
        self, messages: Sequence[Mapping[str, Any]], tools: Sequence[Mapping[str, Any]]
    ) -> Mapping[str, Any]:
        reply = self._provider.complete(messages, tools)
        self.last_content = str(reply.get("content") or "")
        self.empty_replies += is_empty_reply(reply)
        return reply


class AnswerCheck:
    """The sandbox the kernel verify gate runs its command in. Exit 0 only when the family's
    verify_answer accepts the latest reply; the failure text is the family's safe message."""

    def __init__(self, family, scenario, tap: ReplyTap) -> None:
        self._family, self._scenario, self._tap = family, scenario, tap

    def run_command(self, cmd: str) -> CommandResult:
        text = self._tap.last_content
        ok, message = self._family.verify_answer(self._scenario, first_json_object(text) or text)
        return CommandResult(0 if ok else 1, stdout="" if ok else message)

    def close(self) -> None:
        return None


def _pin_skills(directory: Path) -> None:
    lock = SkillLock.in_directory(directory)
    for skill in sorted(directory.glob("*/SKILL.md")):
        lock.set(skill.parent.name, hashlib.sha256(skill.read_bytes()).hexdigest())


def skill_tools(family, directory: Path) -> list:
    """Install the family's procedures as skills and return the progressive-disclosure tools."""
    if family.install_skills is None:
        return []
    family.install_skills(directory)
    if not (directory / LOCK_FILENAME).exists():
        _pin_skills(directory)
    index = SkillIndex.from_directory(directory)
    return [LoadSkill(index), ReadSkillResource(index)]
