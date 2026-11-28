import pytest
from feat_subagents_fakes import scenario, scenario_tools

from study.features.subagents.domains import DOMAINS, LAYERS, domain_view, members
from study.features.subagents.scoped_tools import build_domain_tools, shared_sim
from telco.common.toollog import ToolLog

WRITE = ("rollback_change", "reroute_traffic", "open_ticket", "restart_element", "device_cli")


def _tools(world):
    log = ToolLog()
    return build_domain_tools(world, shared_sim(scenario_tools(world, log)), log), log


def _alarm_ids(tool) -> set[str]:
    seen, page, pages = set(), 1, 1
    while page <= pages:
        head, *rows = tool.execute({"page": page}).splitlines()
        pages = int(head.rsplit(" of ", 1)[1])
        seen.update(row.split()[0] for row in rows)
        page += 1
    return seen


def test_layers_partition_every_element():
    world = scenario().world
    parts = [members(world, d) for d in DOMAINS]
    assert sum(len(p) for p in parts) == len(world.elements)
    assert set().union(*parts) == set(world.elements)
    assert all(parts[i].isdisjoint(parts[j]) for i in range(3) for j in range(i))
    assert {k for ks in LAYERS.values() for k in ks} == {e.kind for e in world.elements.values()}


@pytest.mark.parametrize("domain", DOMAINS)
def test_query_alarms_shows_only_this_layers_alarms(domain):
    world = scenario(1, "medium").world
    by_domain, _ = _tools(world)
    query = next(t for t in by_domain[domain] if t.name == f"{domain}_query_alarms")
    shown = _alarm_ids(query)
    own = {a.id for a in domain_view(world, domain).alarms}
    assert shown == own and shown
    others = {a.id for d in DOMAINS if d != domain for a in domain_view(world, d).alarms}
    assert shown.isdisjoint(others)


def test_layers_together_cover_the_whole_feed():
    world = scenario(1, "medium").world
    union = {a.id for d in DOMAINS for a in domain_view(world, d).alarms}
    assert union == {a.id for a in world.alarms}


def test_other_layers_alarms_elements_and_changes_are_unknown():
    world = scenario(2, "easy").world
    by_domain, log = _tools(world)
    radio = {t.name: t for t in by_domain["radio"]}
    foreign = next(a for a in world.alarms if a.element not in members(world, "radio"))
    assert "unknown alarm" in radio["radio_get_alarm"].execute({"alarm_id": foreign.id})
    assert "unknown element" in radio["radio_get_element"].execute({"element_id": foreign.element})
    assert "unknown element" in radio["radio_query_alarms"].execute({"element": foreign.element})
    change = next(c for c in world.changes if c.target not in members(world, "radio"))
    assert "unknown change" in radio["radio_get_change"].execute({"change_id": change.id})
    listed = radio["radio_list_changes"].execute({})
    assert all(f"target={t}" not in listed for t in members(world, "transport"))
    assert all(e.name != "get_alarm" or e.ok is False for e in log.events)


def test_every_scoped_tool_is_read_only_and_distinctly_named():
    by_domain, _ = _tools(scenario().world)
    names = [t.name for group in by_domain.values() for t in group]
    assert len(names) == len(set(names)) == 15
    assert all(
        str(t.risk) == "read" or t.risk.name == "READ" for g in by_domain.values() for t in g
    )
    assert not any(w in n for n in names for w in WRITE)
    assert all(n.split("_", 1)[0] in DOMAINS for n in names)


def test_calls_are_logged_under_the_original_tool_name():
    world = scenario().world
    by_domain, log = _tools(world)
    by_domain["core"][0].execute({})
    assert [e.name for e in log.events] == ["query_alarms"]
