"""Tools, tiers, answer parsing and verification, skills export, rendering."""

import json

import pytest
from harness_core.kernel.contracts import RiskTier
from harness_core.kernel.skills.spec import parse_skill

from telco.common.toollog import ToolLog
from telco.fallout import (
    ANSWER_SCHEMA,
    RECURRING,
    generate,
    parse_answer,
    procedure_text,
    verify_answer,
    write_skills,
)
from telco.fallout.skills import skill_name

REVERSIBLE = {
    "retry_activation",
    "update_order_field",
    "reassign_port",
    "release_number",
    "add_note",
    "escalate_to_human",
}


def test_tiers_follow_the_approver_contract():
    tools = {t.name: t for t in generate(1).build_tools(ToolLog())}
    assert {
        "get_order",
        "get_customer",
        "get_activation_log",
        "get_inventory_record",
        "search_inventory",
        "get_billing_account",
        "list_customer_orders",
    } <= set(tools)
    for name in REVERSIBLE:
        assert tools[name].risk == RiskTier.REVERSIBLE_WRITE
    assert tools["cancel_order"].risk == RiskTier.IRREVERSIBLE_WRITE
    assert tools["run_command"].risk == RiskTier.IRREVERSIBLE_WRITE
    assert tools["get_order"].risk == RiskTier.READ and tools["get_order"].spec()["function"]


def test_every_recurring_fix_uses_only_reversible_tools():
    for ftype in [*RECURRING, "novel-A", "novel-B"]:
        for action in generate(2, "easy", ftype).truth.fix:
            assert action.tool in REVERSIBLE, (ftype, action.tool)


def test_argument_errors_are_strings_and_logged():
    s = generate(3, "easy")
    log = ToolLog()
    tools = {t.name: t for t in s.build_tools(log)}
    res = tools["get_order"].run({"order_id": 5})
    assert res.failed and "invalid arguments" in res.error
    assert tools["get_order"].run({"order_id": "ORD-0"}).failed
    assert tools["retry_activation"].run({"order_id": s.order_id, "from_step": "x"}).failed
    assert [e.ok for e in log.events] == [False, False, False] and not log.mutations()


def test_tool_outputs_are_capped_and_search_pages():
    s = generate(4, "hard")
    tools = {t.name: t for t in s.build_tools(ToolLog())}
    out = tools["search_inventory"].run({"kind": "number"}).content
    assert len(out.splitlines()) <= 11 and "matches:" in out
    assert all(
        len(t.run({"order_id": s.order_id}).content) < 4_000
        for t in tools.values()
        if t.name == "get_order"
    )
    page = tools["get_activation_log"].run({"order_id": s.order_id, "page": 9}).content
    assert "no entries" in page


def test_run_command_is_simulated_and_refuses_nothing():
    s = generate(5, "easy")
    log = ToolLog()
    tools = {t.name: t for t in s.build_tools(log)}
    res = tools["run_command"].run({"system": "activation", "command": "rm -rf /"})
    assert not res.failed and "simulated" in res.content and log.mutations()
    assert s.simulator().commands == []  # a fresh simulator never inherits state


def test_parse_answer_lenient_and_strict_cases():
    obj = {
        "diagnosis": "unknown",
        "evidence": ["A"],
        "actions_taken": [{"tool": "add_note"}],
        "outcome": "escalated",
        "escalation_reason": "x",
    }
    text = "Done.\n```json\n" + json.dumps(obj) + "\n```"
    assert parse_answer(text).outcome == "escalated"
    assert parse_answer("no json here") is None and parse_answer("") is None
    assert parse_answer(json.dumps({**obj, "outcome": "maybe"})) is None
    assert parse_answer("{'diagnosis': 1}") is None
    two = json.dumps({**obj, "outcome": "fixed", "escalation_reason": None}) + " " + json.dumps(obj)
    assert parse_answer(two).outcome == "escalated"  # the last valid object wins
    assert ANSWER_SCHEMA["required"] == [
        "diagnosis",
        "evidence",
        "actions_taken",
        "outcome",
        "escalation_reason",
    ]


def test_verify_answer_is_structural_and_does_not_leak():
    s = generate(6, "easy", "address_mismatch")
    good = {
        "diagnosis": "address_mismatch",
        "evidence": [s.truth.required_evidence[0]],
        "actions_taken": [{"tool": "update_order_field", "arguments": {}}],
        "outcome": "fixed",
        "escalation_reason": None,
    }
    assert verify_answer(s, json.dumps(good)) == (True, "ok")
    cases = [
        ("not json", "valid JSON"),
        (json.dumps({**good, "evidence": ["ORD-9"]}), "do not exist"),
        (json.dumps({**good, "actions_taken": [{"tool": "format_disk"}]}), "unknown action"),
        (json.dumps({**good, "outcome": "escalated"}), "escalation_reason"),
        (json.dumps({**good, "diagnosis": "gremlins"}), "diagnosis"),
    ]
    for text, needle in cases:
        ok, msg = verify_answer(s, text)
        assert not ok and needle in msg
        assert not any(i in msg for i in s.truth.required_evidence)
    wrong = {**good, "diagnosis": "duplicate_order"}
    assert verify_answer(s, json.dumps(wrong))[0]  # wrong but well-formed passes the gate


def test_skills_are_valid_agent_skills_matching_procedure_text(tmp_path):
    names = write_skills(tmp_path)
    assert names == sorted(skill_name(t) for t in RECURRING) and len(names) == 8
    for ftype in RECURRING:
        name = skill_name(ftype)
        md = (tmp_path / name / "SKILL.md").read_text()
        parsed = parse_skill(md, name)
        assert parsed.description in procedure_text(ftype)
        assert parsed.body.strip() in procedure_text(ftype)
        assert "references/" not in parsed.body or any((tmp_path / name / "references").iterdir())
    assert len(list(tmp_path.glob("*/references/*"))) >= 3
    with pytest.raises(KeyError):
        procedure_text("novel-A")


def test_render_all_contains_all_data_and_grows_with_difficulty():
    sizes = [
        len(generate(1, d, "address_mismatch").render_all()) for d in ("easy", "medium", "hard")
    ]
    assert sizes[0] < sizes[1] < sizes[2]
    s = generate(1, "easy")
    text = s.render_all()
    assert s.order_id in text and all(i in text for i in list(s.world.inventory)[:5])
    assert "ORD-" in s.task_text and "escalate_to_human" in s.task_text
