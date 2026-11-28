"""Environment names, condition labels and the memory size cap of the memory feature.

There is no default memory location: the learned condition without one is a loud error. The only
default is the condition of the generic `memory` arm, `blank` (tools, nothing stored), which needs
no input; it is recorded in every row as `memory_cond`."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from harness_core.kernel.memory.files import DEFAULT_MAX_CHARS

DIR_ENV = "STUDY_MEMORY_DIR"
COND_ENV = "STUDY_MEMORY_COND"
LEARNED, SEEDED, BLANK = "learned", "seeded", "blank"
CONDITIONS = (LEARNED, SEEDED, BLANK)
MAX_CHARS = DEFAULT_MAX_CHARS  # the kernel's cap per memory file, also what LEARN is told


class MemoryConfigError(RuntimeError):
    """The memory experiment is mis-configured; never recovered from, always reported."""


def condition_of(explicit: str | None, environ: Mapping[str, str] = os.environ) -> str:
    cond = (explicit or environ.get(COND_ENV, "") or BLANK).strip()
    if cond not in CONDITIONS:
        raise MemoryConfigError(f"memory condition must be one of {CONDITIONS}; set {COND_ENV}")
    return cond


def directory_of(explicit: str | Path | None, environ: Mapping[str, str] = os.environ) -> Path:
    raw = str(explicit or environ.get(DIR_ENV, "")).strip()
    if not raw:
        raise MemoryConfigError(f"the learned condition needs a memory directory; set {DIR_ENV}")
    path = Path(raw)
    if not path.is_dir():
        raise MemoryConfigError(f"memory directory '{path}' does not exist")
    return path
