from feat_subagents_fakes import (
    RoutedProvider,
    delegation,
    endless,
    failing,
    reply,
    scenario,
)

from study.arms.harness import LIMITS
from study.features.subagents.domains import DOMAINS


def run(provider, **kw):
    world = scenario(0, "easy").world
    provider = provider(world) if callable(provider) else provider
    deleg, log = delegation(world, provider, **kw)
    return deleg, log, deleg.investigate(), provider


def test_three_children_return_validated_findings():
    deleg, _, text, provider = run(lambda w: RoutedProvider(w, [reply("x")]))
    c = deleg.controls
    assert (c["children"], c["children_ok"], c["children_failed"], c["budget_slices"]) == (
        3,
        3,
        0,
        3,
    )
    assert c["child_steps"] == 6 and c["child_tool_calls"] == 3 and c["child_denied_calls"] == 0
    assert c["child_tokens"] == 6 * 15 and c["ledger_exhausted"] is False
    assert all(f"{d}: suspected_element=" in text for d in DOMAINS)
    assert provider.parent_calls == 0  # children never touch the parent's script


def test_children_overlap_so_wall_is_below_the_serial_sum():
    deleg, *_ = run(lambda w: RoutedProvider(w, [reply("x")], delay=0.25))
    c = deleg.controls
    assert c["children_ok"] == 3
    assert c["serial_seconds_estimate"] >= 3 * 2 * 0.25 * 0.95  # two calls each
    assert c["parallel_seconds"] < 0.7 * c["serial_seconds_estimate"]


def test_a_failing_child_does_not_fail_the_run():
    behaviour = {"transport": failing}
    deleg, _, text, _ = run(lambda w: RoutedProvider(w, [reply("x")], behaviour))
    c = deleg.controls
    assert (c["children"], c["children_ok"], c["children_failed"]) == (3, 2, 1)
    assert "transport: no usable finding (failed)" in text
    assert "radio: suspected_element=" in text and "core: suspected_element=" in text


def test_every_child_failing_still_returns_text():
    deleg, _, text, _ = run(
        lambda w: RoutedProvider(w, [reply("x")], dict.fromkeys(DOMAINS, failing))
    )
    assert deleg.controls["children_failed"] == 3 and text.count("no usable finding") == 3


def test_slices_are_shared_and_never_overspent_across_threads():
    # the parent already used 21 of 30 steps: 9 are left, 3 per child, exactly
    deleg, _, text, provider = run(
        lambda w: RoutedProvider(w, [reply("x")], dict.fromkeys(DOMAINS, endless)), steps=21
    )
    c = deleg.controls
    assert c["child_steps"] == 9 <= LIMITS.max_steps - 21
    assert all(n == 3 for n in provider.child_calls.values())
    assert c["children_slice_stopped"] == 3 and c["children_ok"] == 0
    assert c["budget_slices"] == 3 and "no usable finding" in text


def test_no_budget_left_means_children_are_refused_and_nothing_runs():
    deleg, _, text, provider = run(lambda w: RoutedProvider(w, [reply("x")]), steps=29)
    c = deleg.controls
    assert (c["children_refused"], c["budget_slices"], c["child_steps"]) == (3, 0, 0)
    assert c["ledger_exhausted"] is True and sum(provider.child_calls.values()) == 0
    assert text.count("no usable finding (refused)") == 3


def test_fan_out_runs_once_and_repeats_return_the_same_findings():
    world = scenario().world
    provider = RoutedProvider(world, [reply("x")])
    deleg, _ = delegation(world, provider)
    first = deleg.investigate()
    calls = sum(provider.child_calls.values())
    assert deleg.investigate() == first and sum(provider.child_calls.values()) == calls


def test_a_run_that_never_delegates_records_zero_children():
    world = scenario().world
    deleg, _ = delegation(world, RoutedProvider(world))
    assert deleg.controls["children"] == 0 and deleg.controls["parallel_seconds"] == 0.0
