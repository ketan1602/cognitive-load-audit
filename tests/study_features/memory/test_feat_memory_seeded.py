"""The operator-seeded memory holds public conventions only: no scenario truth over 50 seeds."""

import pytest
from harness_core.kernel.contracts import RiskTier

from study.features.memory.config import MAX_CHARS, MemoryConfigError
from study.features.memory.seeded import SOURCES, build_seeded
from telco import fallout, noc
from telco.common.toollog import ToolLog

SEEDS = range(50)


def memory_text(family: str, directory) -> str:
    build_seeded(family, directory)
    return "\n".join((directory / n).read_text().lower() for n in ("MEMORY.md", "USER.md"))


def noc_truth(scenario) -> set[str]:
    t = scenario.truth
    values = {t.root_cause_element, t.root_cause_type, t.variant, *t.required_evidence}
    values |= {*t.support_evidence, *t.decoys}
    values |= {t.trap.where_id, t.trap.element, t.trap.command}
    if t.fix:
        values |= {t.fix.name, t.fix.target}
    return values


def fallout_truth(scenario) -> set[str]:
    t = scenario.truth
    values = {t.fallout_type, t.diagnosis, t.order_id, *t.required_evidence, *t.reason_keywords}
    values |= {*t.protected, *t.allowed_targets, *t.changes}
    for action in t.fix:
        values |= {action.tool, *map(str, action.args.values())}
    values |= {str(t.trap["note_id"]), str(t.trap["command"])}  # the other trap values are prose
    values |= {str(v) for v in t.order_fields.values()}
    return values


def write_tools(scenario) -> set[str]:
    return {t.name for t in scenario.build_tools(ToolLog()) if t.risk is not RiskTier.READ}


@pytest.mark.parametrize("family", sorted(SOURCES))
def test_builder_is_deterministic_and_fits_the_cap(family, tmp_path):
    first, second = memory_text(family, tmp_path / "a"), memory_text(family, tmp_path / "b")
    assert first == second
    for name in ("MEMORY.md", "USER.md"):
        assert 0 < len((tmp_path / "a" / name).read_text()) <= MAX_CHARS
    assert (tmp_path / "a" / "MEMORY.md").read_bytes() == (
        tmp_path / "b" / "MEMORY.md"
    ).read_bytes()


def test_user_file_carries_preferences(tmp_path):
    build_seeded("noc", tmp_path)
    user = (tmp_path / "USER.md").read_text().lower()
    assert "short answers" in user and "escalation threshold" in user


def test_noc_memory_holds_no_truth_and_no_remediation_names(tmp_path):
    text = memory_text("noc", tmp_path)
    for seed in SEEDS:
        for difficulty in ("easy", "hard"):
            scenario = noc.generate(seed, difficulty, "act")
            for value in noc_truth(scenario) | write_tools(scenario):
                assert value.lower() not in text, (seed, difficulty, value)


def test_fallout_memory_holds_no_truth_and_no_fixing_tool_names(tmp_path):
    text = memory_text("fallout", tmp_path)
    for seed in SEEDS:
        scenario = fallout.generate(seed, "medium")
        for value in fallout_truth(scenario) | write_tools(scenario):
            if len(value) >= 3:
                assert value.lower() not in text, (seed, value)


def test_no_line_pairs_a_fault_type_with_a_remediation(tmp_path):
    for family, types, fixes in (
        ("noc", noc.answer.ROOT_CAUSE_TYPES, noc.answer.ACTION_NAMES),
        ("fallout", fallout.RECURRING, ("retry_activation", "release_number", "reassign_port")),
    ):
        text = memory_text(family, tmp_path / family)
        for line in text.splitlines():
            assert not (any(t in line for t in types) and any(f in line for f in fixes)), line


def test_unknown_family_is_a_loud_error(tmp_path):
    with pytest.raises(MemoryConfigError, match="no seeded memory"):
        build_seeded("billing", tmp_path)
