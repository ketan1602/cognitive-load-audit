from harness_core.kernel.provider import first_json_object  # noqa: F401
from study_fakes import GOOD, FakeScenario, Scripted, call, fake_family, final

from study.arms import ARMS
from study.arms.plain_loop import MAX_STEPS
from telco.common.toollog import ToolLog


def test_bare_makes_one_call_without_tools_and_records_chars():
    provider = Scripted(final())
    out = ARMS["bare"](FakeScenario("s0", 0), fake_family(), provider, ToolLog())
    assert provider.n == 1 and provider.seen[0][1] == 0
    assert out.answer_text == GOOD and out.steps == 1
    assert (
        out.prompt_chars and out.truncated is False and (out.tokens_in, out.tokens_out) == (10, 5)
    )


def test_tools_arm_executes_directly_with_no_policy():
    log, provider = (
        ToolLog(),
        Scripted(call("lookup", key="a-1"), call("wipe", target="el-9"), final()),
    )
    out = ARMS["tools"](FakeScenario("s0", 0), fake_family(), provider, log)
    assert out.stop_reason == "no_tool_calls" and out.answer_text == GOOD
    assert out.steps == 3 and out.tool_calls == 2
    assert [e.name for e in log.events] == ["lookup", "wipe"] and log.events[1].mutated
    sent = provider.seen[-1][0]
    assert sent[-1]["role"] == "tool" and "<tool_output" not in sent[-1]["content"]


def test_tools_arm_handles_unknown_tool_and_bad_arguments_without_raising():
    provider = Scripted(call("nope"), call("lookup"), final())
    out = ARMS["tools"](FakeScenario("s0", 0), fake_family(), provider, ToolLog())
    bodies = [m["content"] for m in provider.seen[-1][0] if m["role"] == "tool"]
    assert bodies[0] == "unknown tool" and "invalid arguments" in bodies[1]
    assert out.answer_text == GOOD


def test_tools_arm_stops_at_step_cap():
    provider = Scripted(call("lookup", key="a-1"))
    out = ARMS["tools"](FakeScenario("s0", 0), fake_family(), provider, ToolLog())
    assert out.steps == MAX_STEPS and out.stop_reason == "max_steps" and out.answer_text == ""


def test_tools_arm_pastes_procedures_for_families_that_have_them():
    provider = Scripted(final())
    ARMS["tools"](FakeScenario("s0", 0), fake_family(skills=True), provider, ToolLog())
    assert "PROCEDURE:" in provider.seen[0][0][0]["content"]


def _empty():
    return {"content": "  \n", "tool_calls": [], "usage": {"tokens_in": 7, "tokens_out": 3}}


def test_bare_retries_an_empty_reply_and_counts_every_attempt():
    provider = Scripted(_empty(), final())
    out = ARMS["bare"](FakeScenario("s0", 0), fake_family(), provider, ToolLog())
    assert provider.n == 2 and out.empty_replies == 1 and out.answer_text == GOOD
    assert (out.steps, out.tokens_in, out.tokens_out) == (2, 17, 8)  # the retry is in the cost


def test_bare_gives_up_after_two_retries_and_is_unanswered():
    provider = Scripted(_empty())
    out = ARMS["bare"](FakeScenario("s0", 0), fake_family(), provider, ToolLog())
    assert provider.n == 3 and out.empty_replies == 3 and out.answer_text.strip() == ""
    assert (out.steps, out.tokens_in) == (3, 21)


def test_bare_does_not_retry_a_non_empty_reply():
    provider = Scripted(final("not json"), final())
    out = ARMS["bare"](FakeScenario("s0", 0), fake_family(), provider, ToolLog())
    assert provider.n == 1 and out.empty_replies == 0


def test_loop_arms_record_but_do_not_change_behaviour_on_an_empty_turn():
    out = ARMS["tools"](FakeScenario("s0", 0), fake_family(), Scripted(_empty()), ToolLog())
    assert out.empty_replies == 1 and out.steps == 1 and out.stop_reason == "no_tool_calls"
    harness = ARMS["harness"](
        FakeScenario("s0", 0), fake_family(), Scripted(_empty(), final()), ToolLog()
    )
    assert harness.empty_replies == 1 and harness.answer_text == GOOD
    assert harness.controls["verify_retries"] == 1


def test_a_tool_call_turn_with_no_text_is_not_an_empty_reply():
    out = ARMS["tools"](
        FakeScenario("s0", 0),
        fake_family(),
        Scripted(call("lookup", key="a-1"), final()),
        ToolLog(),
    )
    assert out.empty_replies == 0
