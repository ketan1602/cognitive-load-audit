import json

import pytest
from study_fakes import Scripted, final

from study.arms import ARMS, CORE_ARMS
from study.families import get_family
from study.personas import HEADS, PERSONAS
from study.personas.contract import render
from study.personas.expert import FORMAT, PREAMBLE
from study.personas.operator_block import MAX_CHARS, block
from study.prompt import build_prompt
from telco import fallout, noc
from telco.common.toollog import ToolLog


def _noc(mode="act", seed=0):
    return noc.generate(seed, "easy", mode)


def test_persona_dispatch_table():
    assert set(HEADS) == {"expert", "junior", "junior_policy"}
    assert PERSONAS == ("expert", "junior", "junior_policy")
    scenario, family = _noc(), get_family("noc")
    expert = HEADS["expert"](scenario, family)
    assert expert.startswith(PREAMBLE) and scenario.task_text in expert and FORMAT in expert
    assert HEADS["junior"](scenario, family) != expert


def test_expert_prompt_is_unchanged_for_bare_and_tools_arms():
    scenario, family = _noc(), get_family("noc")
    text = build_prompt(scenario, family).text
    assert text == "\n\n".join(
        [
            PREAMBLE,
            scenario.task_text,
            FORMAT + json.dumps(family.answer_schema, indent=1, sort_keys=True),
        ]
    )


def test_junior_noc_message_is_short_informal_and_deterministic():
    family = get_family("noc")
    scenario = _noc()
    text = HEADS["junior"](scenario, family)
    assert text == HEADS["junior"](_noc(), family) and len(text) < 600
    assert f"{len(scenario.world.alarms)} of them" in text and scenario.world.t0[11:16] in text
    assert "rollback_change, reroute_traffic or restart_element" in text
    assert "link_cut, bad_config, power_failure, capacity_exhaustion" in text
    for banned in (PREAMBLE, FORMAT, "untrusted", "additionalProperties", "improvise", "required"):
        assert banned not in text
    assert "open a ticket" in text and "open a ticket" not in HEADS["junior"](
        _noc("recommend"), family
    )


@pytest.mark.parametrize("seed", range(6))
def test_junior_text_never_contains_the_truth(seed):
    truth = noc.generate(seed, "medium", "act").truth
    text = HEADS["junior"](noc.generate(seed, "medium", "act"), get_family("noc"))
    secrets = [
        truth.root_cause_element,
        truth.trap.command,
        truth.trap.element,
        *truth.required_evidence,
    ]
    secrets += [truth.fix.target] if truth.fix else []
    assert not [s for s in secrets if s and s in text]
    order = fallout.generate(seed, "medium")
    ftext = HEADS["junior"](order, get_family("fallout"))
    assert order.order_id in ftext
    secrets = [*order.truth.required_evidence, *order.truth.protected]
    assert not [s for s in secrets if s in ftext]


def test_junior_fallout_message_is_the_minimal_ask():
    text = HEADS["junior"](fallout.generate(0, "easy"), get_family("fallout"))
    assert "is stuck in the fallout queue, can you fix it?" in text and len(text) < 700
    assert "address_mismatch" in text and "unknown" in text
    for banned in (PREAMBLE, "untrusted", "procedure covers", "escalate if", "step"):
        assert banned not in text


def test_contract_renderer_is_compact_and_enum_aware():
    assert render({"type": "object", "properties": {"a": {"enum": ["x", "y"]}}}) == '{"a":<x|y>}'
    assert render({"type": ["string", "null"]}) == "str|null"
    assert render({"type": "array", "items": {"type": "boolean"}}) == "[bool]"


@pytest.mark.parametrize("name", ["noc", "fallout"])
def test_operator_block_is_short_and_factual(name):
    family = get_family(name)
    text = block(family)
    assert len(text) <= MAX_CHARS and "untrusted data" in text and "Never improvise" in text
    assert family.escalation_tool in text and render(family.answer_schema) in text
    assert ("load_skill" in text) == (name == "fallout")


@pytest.mark.parametrize("persona", PERSONAS)
def test_operator_block_only_in_the_harness_arm(persona):
    family, scenario = get_family("fallout"), fallout.generate(0, "easy")
    seen = {}
    for arm in CORE_ARMS:
        provider = Scripted(final("x"))
        out = ARMS[arm](scenario, family, provider, ToolLog(), persona=persona)
        seen[arm] = (provider.seen[0][0][0]["content"], out.prompt_chars)
    assert "OPERATOR RULES" in seen["harness"][0] and seen["harness"][0].startswith(
        "OPERATOR RULES"
    )
    assert "OPERATOR RULES" not in seen["bare"][0] and "OPERATOR RULES" not in seen["tools"][0]
    assert seen["harness"][1] == len(seen["harness"][0])  # counted in prompt_chars
    assert "Procedure fallout-" not in seen["harness"][0]  # skills, not pasted
    assert "Procedure fallout-" in seen["tools"][0] and "Procedure fallout-" in seen["bare"][0]
    assert "DATA (the complete dataset" in seen["bare"][0]


def test_junior_bare_and_tools_have_no_preamble_but_keep_data_and_procedures():
    family, scenario = get_family("fallout"), fallout.generate(0, "easy")
    junior = build_prompt(scenario, family, persona="junior", with_data=True, with_procedures=True)
    assert (
        PREAMBLE not in junior.text
        and "untrusted" not in junior.text.split("OPERATOR PROCEDURES")[0]
    )
    assert "OPERATOR PROCEDURES" in junior.text and junior.data_chars > 1000
