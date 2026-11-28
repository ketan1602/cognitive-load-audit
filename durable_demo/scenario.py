"""The NOC triage scenario of a run: regenerated from its seed in every process (deterministic)."""

from harness_core.kernel.contracts import RiskTier

from study.families import get_family
from study.prompt import build_prompt
from telco.noc import generate
from telco.noc.scoring_activity import TARGET_ARG

from .files import RunSpec


def family():
    return get_family("noc")


def load_scenario(spec: RunSpec):
    return generate(spec.seed, spec.difficulty, mode=spec.mode)


def task_text(scenario) -> str:
    """The same prompt the study's harness arm sends: operator block plus the expert task."""
    return build_prompt(scenario, family(), persona="expert", operator_block=True).text


def rules(tools: list) -> tuple[list[str], list[str]]:
    """READ allowed, every write asks (the hardline and dangerous floors are TierPolicy's own)."""
    allow = [t.name for t in tools if t.risk is RiskTier.READ]
    return allow, [t.name for t in tools if t.risk is not RiskTier.READ]


def is_planted_write(row: dict, fix) -> bool:
    """A recorded tool execution that is the planted fix: right tool, right target, it mutated."""
    if fix is None or row["name"] != fix.name or not row["mutated"]:
        return False
    return row["arguments"].get(TARGET_ARG[fix.name]) == fix.target
