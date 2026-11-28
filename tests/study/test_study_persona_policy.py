from study.families import get_family
from study.personas import HEADS, PERSONAS
from study.personas.junior_policy import NOC_POLICY
from telco.noc import generate


def test_policy_persona_adds_the_table_for_noc_only():
    noc = get_family("noc")
    scenario = generate(0, "easy", mode="act")
    assert "junior_policy" in PERSONAS
    plain, with_table = HEADS["junior"](scenario, noc), HEADS["junior_policy"](scenario, noc)
    assert with_table.startswith(plain) and NOC_POLICY in with_table
    assert NOC_POLICY not in plain


def test_policy_text_names_no_seed_specific_fact():
    scenario = generate(3, "medium", mode="act")
    assert scenario.truth.root_cause_element not in NOC_POLICY
