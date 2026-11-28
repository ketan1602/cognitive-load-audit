"""One memory directory wired for a run: the kernel files, the model-facing tools, the history
store (only when the directory has one) and the layer that shows memory as untrusted data."""

from __future__ import annotations

import re
from pathlib import Path

from harness_core.kernel.memory import MemoryFiles, MemoryLayer, SessionStore, memory_tools

from study.features.memory.store import HISTORY_DB

_SESSION = re.compile(r"[^A-Za-z0-9_.:-]")
_HISTORY_ROLES = ("assistant", "tool")


class Memory:
    def __init__(self, directory: Path, max_chars: int, *, history: bool) -> None:
        self.directory = directory
        self.files = MemoryFiles(directory, max_chars)
        self.store = SessionStore(directory / HISTORY_DB) if history else None
        self._layer = MemoryLayer(self.files)

    @classmethod
    def for_test(cls, directory: Path, max_chars: int) -> Memory:
        """History search is offered only when an earlier LEARN left a history database."""
        return cls(directory, max_chars, history=(directory / HISTORY_DB).is_file())

    def tools(self) -> list:
        return memory_tools(self.files, self.store)

    def inject(self, task: str) -> tuple[str, int]:
        """The task followed by the wrapped memory, and the characters memory added."""
        text = self._layer.with_task(task)
        return text, len(text) - len(task)

    def record_history(self, session_id: str, messages) -> int:
        if self.store is None:
            return 0
        sid = _SESSION.sub("_", session_id)
        rows = [m for m in messages if m.get("role") in _HISTORY_ROLES]
        ids = [self.store.record(sid, m["role"], str(m.get("content") or "")) for m in rows]
        return sum(1 for i in ids if i is not None)

    def close(self) -> None:
        if self.store is not None:
            self.store.close()

    def __enter__(self) -> Memory:
        return self

    def __exit__(self, *exc) -> None:
        self.close()
