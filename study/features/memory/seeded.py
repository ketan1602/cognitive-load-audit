"""Build the OPERATOR-seeded memory directory: deterministic and family-specific.

Entries go through the kernel's own writer (scrubbed, one line each, size-capped) with a fixed
clock, so the same family always yields byte-identical files. The builder takes the family name
and nothing else: it cannot see a scenario, so it cannot hold scenario truth."""

from __future__ import annotations

from pathlib import Path

from harness_core.kernel.memory.files import MEMORY, USER, MemoryFiles

from study.features.memory import seeded_fallout, seeded_noc
from study.features.memory.config import MAX_CHARS, MemoryConfigError

FIXED_EPOCH = 1_767_225_600  # 2026-01-01T00:00:00Z, so the files do not depend on the day
SOURCES = {"noc": seeded_noc, "fallout": seeded_fallout}


def build_seeded(family_name: str, directory: Path, max_chars: int = MAX_CHARS) -> None:
    source = SOURCES.get(family_name)
    if source is None:
        raise MemoryConfigError(f"no seeded memory for family '{family_name}': {sorted(SOURCES)}")
    directory.mkdir(parents=True, exist_ok=True)
    files = MemoryFiles(directory, max_chars, clock=lambda: FIXED_EPOCH)
    for name, lines in ((MEMORY, source.MEMORY), (USER, source.USER)):
        for line in lines:
            files.append(name, line)
