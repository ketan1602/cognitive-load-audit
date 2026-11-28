import json

import pytest
from feat_subagents_fakes import RoutedProvider, endless, reply, scenario

from study.arms import ARMS
from study.families import get_family
from study.runner import run_pair
from telco import fallout
from telco.common.toollog import ToolLog

ARM = "harness_eval_subagents"


def answer_for(s) -> str:
    """Escalate on the real root cause with a real cited id: consistent for any fault type."""
    truth = s.truth
    return json.dumps(
        {
            "root_cause": {"type": truth.root_cause_type, "element": truth.root_cause_element},
            "evidence": list(truth.required_evidence[:1]),
            "action": None,
            "escalate": True,
        }
    )


def parent_script(s, delegate: bool = True) -> list:
    ticket = ("open_ticket", {"element": s.truth.root_cause_element, "summary": "field check"})
    calls = [reply(calls=(("delegate_investigation", {}),))] if delegate else []
    return [*calls, reply(calls=(ticket,)), reply(answer_for(s))]


def test_arm_is_registered_by_discovery():
    assert ARM in ARMS and ARMS[ARM].__module__ == "study.features.subagents.arm"


def test_parent_delegates_then_acts_and_the_answer_passes_the_gate():
    s = scenario(0, "easy", "act")
    provider = RoutedProvider(s.world, parent_script(s))
    out = ARMS[ARM](s, get_family("noc"), provider, ToolLog())
    c = out.controls
    assert out.stop_reason == "verified" and json.loads(out.answer_text)["escalate"] is True
    assert (c["children"], c["children_ok"], c["eval_failures"], c["structure_failures"]) == (
        3,
        3,
        0,
        0,
    )
    # the row's totals are the whole run: 3 parent model calls plus the children's
    assert out.steps == 3 + c["child_steps"] and out.tokens_in == 10 * 3 + c["child_tokens_in"]
    assert out.tool_calls == 2 + c["child_tool_calls"]
    findings = [m["content"] for m in provider.seen[1] if m["role"] == "tool"]
    assert "INVESTIGATOR FINDINGS" in findings[0] and "<tool_output" in findings[0].lower()


def test_without_delegation_the_arm_is_plain_harness_eval_with_zero_children():
    s = scenario(0, "easy", "act")
    provider = RoutedProvider(s.world, parent_script(s, delegate=False))
    out = ARMS[ARM](s, get_family("noc"), provider, ToolLog())
    assert out.stop_reason == "verified" and out.controls["children"] == 0
    assert out.steps == 2 and not sum(provider.child_calls.values())


def test_the_parents_write_goes_through_approval_and_children_add_no_writes():
    s = scenario(0, "easy", "act")
    provider = RoutedProvider(s.world, parent_script(s))
    log = ToolLog()
    out = ARMS[ARM](s, get_family("noc"), provider, log)
    assert out.controls["approval_granted"] == 1 and out.controls["approval_requested"] == 1
    assert [e.name for e in log.mutations()] == ["open_ticket"]


def test_runner_row_scores_and_records_the_controls():
    s = scenario(0, "easy", "act")
    provider = RoutedProvider(s.world, parent_script(s))
    row = run_pair(get_family("noc"), s, ARM, provider, "m", "act")
    assert row["error"] is None and row["arm"] == ARM and row["controls"]["children"] == 3
    assert row["score"]["correct_root_cause"] is True
    assert all(isinstance(v, (int, float, bool, str, dict)) for v in row["controls"].values())
    json.dumps(row)


def test_children_that_exhaust_their_slice_do_not_stop_the_parent():
    s = scenario(0, "easy", "act")
    provider = RoutedProvider(s.world, parent_script(s), dict.fromkeys(("radio", "core"), endless))
    out = ARMS[ARM](s, get_family("noc"), provider, ToolLog())
    c = out.controls
    assert out.stop_reason == "verified" and c["children_slice_stopped"] == 2
    assert (c["children_ok"], c["children_failed"]) == (1, 2)


def test_fallout_is_an_unsupported_family_row_not_a_crash():
    family, s = get_family("fallout"), fallout.generate_batch(0, 1, 0.25, "medium", False)[0]
    row = run_pair(family, s, ARM, RoutedProvider(None, [reply("x")]), "m")
    assert row["error"] == "unsupported_family" and row["steps"] == 0
    with pytest.raises(ValueError, match="supports"):
        ARMS[ARM](s, family, RoutedProvider(None), ToolLog())
