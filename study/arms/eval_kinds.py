"""Kinds of consistency failure, from the wording of the check's message. Names only, never text."""

from __future__ import annotations

import re

# (pattern, kind). A message can match several kinds; unmatched text counts as "other".
KINDS = (
    (re.compile(r"no valid answer"), "no_answer"),
    (re.compile(r"does not exist|not found in the data|is not a known"), "unknown_reference"),
    (re.compile(r"no cited alarm"), "evidence_not_near_cause"),
    (re.compile(r"never a planned fix|operator policy"), "policy"),
    (re.compile(r"targets .+, not|one of its links"), "wrong_target"),
    (
        re.compile(r"no such (successful )?call|no ticket|no state-changing|no successful"),
        "claimed_not_done",
    ),
    (re.compile(r"procedure|changed order|only order"), "procedure_mismatch"),
    (re.compile(r"diagnosis"), "diagnosis_contract"),
)


def check_kinds(message: str) -> list[str]:
    found = [kind for pattern, kind in KINDS if pattern.search(message)]
    return found or ["other"]
