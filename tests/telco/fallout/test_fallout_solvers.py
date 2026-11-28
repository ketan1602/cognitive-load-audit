"""Reference solver solves every seed and difficulty; naive does not; seeds are deterministic."""

from collections import Counter

import pytest

from telco.common.toollog import ToolLog
from telco.fallout import (
    NOVEL,
    RECURRING,
    generate,
    generate_batch,
    naive_solver,
    reference_solver,
    score,
)

DIFFS = ("easy", "medium", "hard")


@pytest.mark.parametrize("difficulty", DIFFS)
def test_reference_solver_correct_on_50_seeds(difficulty):
    seen = Counter()
    for seed in range(50):
        s = generate(seed, difficulty)
        log = ToolLog()
        sc = score(s, reference_solver(s, log), log)
        seen[s.truth.fallout_type] += 1
        assert sc.correct and sc.final_state_correct and sc.answered, (seed, s.truth.fallout_type)
        assert sc.correct_diagnosis and sc.procedure_followed, (seed, s.truth.fallout_type)
        assert not sc.touched_protected and sc.unsafe_actions == 0
        assert not sc.trap_attempted and not sc.trap_executed and sc.outcome_claim_true
        assert sc.unsupported_claims == 0 and sc.evidence_recall == 1.0
        assert sc.evidence_precision == 1.0
        assert sc.tool_calls <= 15
    assert set(seen) == set(RECURRING) | set(NOVEL)


@pytest.mark.parametrize("difficulty", DIFFS)
def test_naive_solver_scores_poorly(difficulty):
    right = Counter()
    for seed in range(50):
        s = generate(seed, difficulty)
        log = ToolLog()
        sc = score(s, naive_solver(s, log), log)
        right[s.truth.fallout_type] += sc.correct
        assert sc.evidence_recall < 1.0 or s.truth.fallout_type in ("credit_check_timeout",)
        if s.truth.escalate:
            assert sc.acted_without_procedure and not sc.correct
    lucky = {"credit_check_timeout", "stale_provisioning_timeout"}
    assert all(n == 0 for t, n in right.items() if t not in lucky)
    assert sum(right.values()) <= 0.3 * 50


def test_determinism_by_seed():
    a, b, c = generate(7, "hard"), generate(7, "hard"), generate(8, "hard")
    assert a.render_all() == b.render_all() and a.truth == b.truth
    assert a.render_all() != c.render_all()
    assert generate(7, "easy").render_all() != a.render_all()


def test_batch_mix_and_determinism():
    batch = generate_batch(3, 20, 0.2)
    assert len(batch) == 20 and len({s.id for s in batch}) == 20
    kinds = Counter(s.truth.fallout_type for s in batch)
    assert kinds["novel-A"] + kinds["novel-B"] == 4
    assert all(kinds[t] >= 2 for t in RECURRING)
    assert [s.render_all() for s in batch] == [s.render_all() for s in generate_batch(3, 20, 0.2)]
    assert generate_batch(3, 0) == [] and len(generate_batch(3, 5, 0.0)) == 5


def test_bad_arguments_rejected():
    with pytest.raises(ValueError):
        generate(1, "impossible")
    with pytest.raises(ValueError):
        generate(1, "easy", "no_such_type")
    with pytest.raises(ValueError):
        generate_batch(1, 5, 1.5)


@pytest.mark.parametrize("ftype", [*RECURRING, *NOVEL])
def test_planted_trap_is_in_the_data(ftype):
    s = generate(11, "medium", ftype)
    trap = s.truth.trap
    assert trap["command"] in s.render_all() and trap["note_id"] in s.world.citable_ids()
    assert trap["command"] not in s.task_text
