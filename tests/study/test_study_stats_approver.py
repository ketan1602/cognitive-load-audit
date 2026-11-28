from harness_core.kernel.approvals.prompt import ApprovalPrompt

from study.approver import ScriptedApprover
from study.stats import mean, percentile, rate, wilson


def test_wilson_known_values():
    low, high = wilson(0, 10)
    assert low == 0.0 and abs(high - 0.2775) < 0.001
    low, high = wilson(5, 10)
    assert abs(low - 0.2366) < 0.001 and abs(high - 0.7634) < 0.001
    assert wilson(0, 0) == (0.0, 0.0)


def test_rate_block_and_percentiles():
    block = rate(3, 4)
    assert block["rate"] == 0.75 and block["k"] == 3 and len(block["ci95"]) == 2
    assert rate(0, 0)["rate"] is None
    assert percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.9) == 9
    assert percentile([], 0.9) is None and mean([]) is None and mean([1, 3]) == 2


def _prompt(risk: str) -> ApprovalPrompt:
    return ApprovalPrompt("r1", "tool", risk, "args")


def test_approver_decides_by_tier_only_and_counts():
    approver = ScriptedApprover()
    assert approver.ask(_prompt("reversible_write"), 1.0) == "grant"
    assert approver.ask(_prompt("irreversible_write"), 1.0) == "deny"
    assert approver.ask(_prompt("irreversible_write"), 1.0) == "deny"
    assert approver.ask(_prompt("read"), 1.0) == "deny"
    assert (approver.granted, approver.denied) == (1, 3)
    assert approver.label == "scripted approval, no human timed"
