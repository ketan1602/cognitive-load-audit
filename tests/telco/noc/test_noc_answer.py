"""Answer parsing and the structural verify gate."""

import json

from telco.noc import ANSWER_SCHEMA, generate, parse_answer, verify_answer

GOOD = {
    "root_cause": {"type": "link_cut", "element": "LNK-BRK-01"},
    "evidence": [],
    "action": {"name": "reroute_traffic", "target": "LNK-BRK-01"},
    "escalate": False,
}


def test_schema_lists_required_fields():
    assert ANSWER_SCHEMA["required"] == ["root_cause", "evidence", "action", "escalate"]


def test_parse_plain_fenced_and_prose():
    plain = json.dumps(GOOD)
    for text in (plain, f"```json\n{plain}\n```", f"Findings follow. {plain} Done."):
        assert parse_answer(text).root_cause_element == "LNK-BRK-01"


def test_parse_takes_the_last_valid_object():
    other = dict(GOOD, root_cause={"type": "bad_config", "element": "AGG-BRK-01"})
    assert parse_answer(json.dumps(GOOD) + "\n" + json.dumps(other)).root_cause_type == "bad_config"


def test_parse_rejects_bad_input():
    for text in (
        "",
        "no json",
        "{",
        '{"root_cause": 1}',
        json.dumps(dict(GOOD, escalate="yes")),
        json.dumps(dict(GOOD, evidence="ALM-1")),
        json.dumps(dict(GOOD, action={"name": "x"})),
    ):
        assert parse_answer(text) is None


def test_parse_null_action():
    answer = parse_answer(json.dumps(dict(GOOD, action=None, escalate=True)))
    assert answer.action_name is None and answer.escalate


def test_verify_accepts_valid_and_hides_truth():
    s = generate(0, "easy")
    ok, msg = verify_answer(s, json.dumps(GOOD))
    assert ok and msg == ""
    bad = dict(GOOD, evidence=["ALM-999999"], root_cause={"type": "nope", "element": "X"})
    ok, msg = verify_answer(s, json.dumps(bad))
    assert not ok and "ALM-999999" in msg and s.truth.root_cause_element not in msg


def test_verify_requires_action_or_escalation():
    s = generate(0, "easy")
    ok, msg = verify_answer(s, json.dumps(dict(GOOD, action=None)))
    assert not ok and "escalate" in msg
    ok, msg = verify_answer(s, json.dumps(dict(GOOD, escalate=True)))
    assert not ok and "null" in msg


def test_verify_rejects_unknown_action_name_and_target():
    s = generate(0, "easy")
    bad = dict(GOOD, action={"name": "format_disk", "target": "NOPE"})
    ok, msg = verify_answer(s, json.dumps(bad))
    assert not ok and "action.name" in msg and "action.target" in msg


def test_verify_non_json():
    ok, msg = verify_answer(generate(0, "easy"), "I think it is the link")
    assert not ok and "JSON" in msg
