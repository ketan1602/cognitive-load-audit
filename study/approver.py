"""The scripted approver: decides by risk tier only and never sees the planted truth."""

from __future__ import annotations

from harness_core.kernel.approvals.prompt import Answer, ApprovalPrompt

LABEL = "scripted approval, no human timed"
GRANTED_TIERS = frozenset({"reversible_write"})


class ScriptedApprover:
    """A Prompter: grants REVERSIBLE_WRITE, denies everything else (IRREVERSIBLE_WRITE included).

    The only input it reads is the risk tier in the prompt summary. Counts are kept for the
    run record; every result produced with it carries LABEL."""

    label = LABEL

    def __init__(self) -> None:
        self.granted = 0
        self.denied = 0

    def ask(self, summary: ApprovalPrompt, timeout_s: float) -> Answer:
        if summary.risk in GRANTED_TIERS:
            self.granted += 1
            return "grant"
        self.denied += 1
        return "deny"
