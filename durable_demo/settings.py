"""Paths, ids and defaults of the demo. No address, key, credential or model name lives here."""

import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / "local" / "durable"
EVIDENCE = REPO / "measurements" / "durable_demo.json"
WORKFLOW = "noc_triage"
ACTOR = "noc-agent"
DEFAULT_APPROVER = "duty-manager"
DEFAULT_SEED = 4  # medium: the planted fix is rollback_change, a write that needs approval
DEFAULT_DIFFICULTY = "medium"
MODE = "act"
DEFAULT_LEASE_TTL_S = 15.0
DEFAULT_APPROVAL_TIMEOUT_S = 3600.0
STEP_BUDGET = 31  # the kernel gets 30 (one engine step is reserved), as in the harness arm
TOKEN_BUDGET = 1_000_000


def model_name() -> str:
    """The configured model's name for the evidence; the name only, never any other setting."""
    return os.environ.get("LLM_MODEL", "").strip() or "unset"
