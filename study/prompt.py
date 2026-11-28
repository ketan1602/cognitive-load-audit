"""The prompt each arm sees: one user message (the kernel loop takes no system message).

The head (who writes the task) depends on the persona: `expert` is the carefully written task
text with preamble and schema, `junior` a short informal ticket. The data section depends on the
arm: bare gets the whole dataset, the arms without skills get the procedures pasted in, and the
harness arm gets the operator-owned block in front, in every persona."""

from __future__ import annotations

from dataclasses import dataclass

from study.personas import HEADS
from study.personas.operator_block import block

MAX_DATA_CHARS = 150_000
SKILLS_HINT = (
    "Operator procedures are installed as skills. Load the one that matches the problem with "
    "load_skill before you change anything."
)
_MARK = "\n[... truncated from the middle ...]\n"


@dataclass(frozen=True)
class Built:
    text: str
    data_chars: int  # characters of dataset sent (0 when the arm has tools instead)
    truncated: bool


def truncate_middle(text: str, limit: int) -> tuple[str, bool]:
    if len(text) <= limit:
        return text, False
    head = (limit - len(_MARK)) // 2
    return text[:head] + _MARK + text[len(text) - (limit - len(_MARK) - head) :], True


def build_prompt(
    scenario,
    family,
    *,
    persona: str = "expert",
    with_data: bool = False,
    with_procedures: bool = False,
    with_skills_hint: bool = False,
    operator_block: bool = False,
) -> Built:
    parts, chars, cut = [HEADS[persona](scenario, family)], 0, False
    if operator_block:
        parts.insert(0, block(family))
    if with_skills_hint:
        parts.append(SKILLS_HINT)
    if with_procedures and family.procedures is not None:
        parts.append("OPERATOR PROCEDURES\n" + family.procedures())
    if with_data:
        data, cut = truncate_middle(scenario.render_all(), MAX_DATA_CHARS)
        parts.append("DATA (the complete dataset; you have no tools)\n" + data)
        chars = len(data)
    return Built("\n\n".join(parts), chars, cut)
