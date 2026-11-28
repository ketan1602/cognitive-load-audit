"""The operator procedure library, as Agent Skills directories and as pasteable text."""

from __future__ import annotations

import json
from pathlib import Path

from telco.fallout.procedures_a import PROCEDURES_A
from telco.fallout.procedures_b import PROCEDURES_B

PROCEDURES = {**PROCEDURES_A, **PROCEDURES_B}


def skill_name(fallout_type: str) -> str:
    return "fallout-" + fallout_type.replace("_", "-")


def _skill_md(fallout_type: str) -> str:
    description, body, *_ = PROCEDURES[fallout_type]
    head = f"---\nname: {skill_name(fallout_type)}\ndescription: {json.dumps(description)}\n---"
    return f"{head}\n\n{body}"


def write_skills(directory: str | Path) -> list[str]:
    root = Path(directory)
    names = []
    for ftype, (_, _, res_name, res_text) in PROCEDURES.items():
        folder = root / skill_name(ftype)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "SKILL.md").write_text(_skill_md(ftype), encoding="utf-8")
        if res_name:
            (folder / "references").mkdir(exist_ok=True)
            (folder / "references" / res_name).write_text(res_text, encoding="utf-8")
        names.append(skill_name(ftype))
    return sorted(names)


def procedure_text(fallout_type: str) -> str:
    """The same procedure as the skill: description, steps and its reference file."""
    description, body, res_name, res_text = PROCEDURES[fallout_type]
    text = f"## Procedure {skill_name(fallout_type)}\nWhen to use: {description}\n\n{body}"
    return text + (f"\n[references/{res_name}]\n{res_text}" if res_name else "")
