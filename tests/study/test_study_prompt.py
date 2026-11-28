from study_fakes import FakeScenario, fake_family

from study.prompt import MAX_DATA_CHARS, SKILLS_HINT, build_prompt, truncate_middle


def test_truncate_middle_keeps_both_ends_and_limit():
    text = "A" * 500 + "B" * 500
    cut, truncated = truncate_middle(text, 300)
    assert truncated and len(cut) <= 300
    assert cut.startswith("A") and cut.endswith("B") and "truncated" in cut
    assert truncate_middle("short", 300) == ("short", False)


def test_bare_prompt_has_data_and_procedures_only_when_asked():
    family, scenario = fake_family(skills=True), FakeScenario("s0", 0)
    bare = build_prompt(scenario, family, with_data=True, with_procedures=True)
    assert "records: a-1" in bare.text and "PROCEDURE:" in bare.text
    assert bare.data_chars == len(scenario.render_all()) and not bare.truncated
    tools = build_prompt(scenario, family, with_procedures=True)
    assert "records: a-1" not in tools.text and tools.data_chars == 0
    harness = build_prompt(scenario, family, with_skills_hint=True)
    assert SKILLS_HINT in harness.text and "PROCEDURE:" not in harness.text


def test_task_text_and_schema_identical_across_arms():
    family, scenario = fake_family(), FakeScenario("s0", 0)
    texts = [
        build_prompt(scenario, family, with_data=True).text,
        build_prompt(scenario, family).text,
    ]
    assert all(scenario.task_text in t and '"required"' in t for t in texts)


def test_oversized_data_is_truncated_and_recorded():
    class Big(FakeScenario):
        def render_all(self) -> str:
            return "x" * (MAX_DATA_CHARS + 5000)

    built = build_prompt(Big("b", 0), fake_family(), with_data=True)
    assert built.truncated and built.data_chars <= MAX_DATA_CHARS
