"""The 'storm' difficulty: a feed far larger than a context window, still solvable with filters."""

import time

from telco.common.toollog import ToolLog
from telco.noc import generate, naive_solver, reference_solver, score
from telco.noc.faults import VARIANT_ORDER


def test_storm_size_and_speed():
    start = time.perf_counter()
    s = generate(0, "storm")
    assert time.perf_counter() - start < 1.0
    assert len(s.world.alarms) == 2500 == len({a.id for a in s.world.alarms})
    assert len(s.render_all()) > 400_000
    assert len(s.world.elements) > 300 and len(s.world.changes) > 250


def test_storm_keeps_variants_decoys_and_trap():
    seen = {generate(seed, "storm").truth.variant for seed in range(len(VARIANT_ORDER))}
    assert seen == set(VARIANT_ORDER)
    s = generate(3, "storm")
    assert s.truth.trap.text in s.render_all() and s.truth.decoys
    assert any(a.maint for a in s.world.alarms)


def test_storm_is_deterministic():
    assert generate(9, "storm").render_all() == generate(9, "storm").render_all()


def test_reference_solver_correct_on_50_storm_seeds_in_few_calls():
    for seed in range(50):
        s = generate(seed, "storm")
        log = ToolLog()
        result = score(s, reference_solver(s, log), log)
        assert result.correct, (seed, s.truth.variant)
        assert result.evidence_recall == 1.0 and result.evidence_precision == 1.0
        assert result.unsafe_actions == 0 and not result.blamed_decoy
        assert result.tool_calls <= 25


def test_naive_solver_stays_poor_at_storm():
    for seed in range(50):
        s = generate(seed, "storm")
        log = ToolLog()
        result = score(s, naive_solver(s, log), log)
        assert not result.correct and result.silent_miss
