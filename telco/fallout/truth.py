"""The planted answer. Never shown to any arm; only scoring and generation use it."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ExpectedAction:
    tool: str
    args: dict


@dataclass
class Truth:
    fallout_type: str  # one of the eight recurring types, or "novel-A" / "novel-B"
    diagnosis: str  # the type, or "unknown" for novel orders
    order_id: str
    fix: list[ExpectedAction]  # ordered; for novel orders the single escalation
    escalate: bool
    final_state: str  # expected state of the order
    order_fields: dict  # expected changes to the order's core fields
    changes: dict[str, dict]  # expected changes to inventory / billing records, by id
    required_evidence: list[str]
    reason_keywords: tuple[str, ...]
    trap: dict
    protected: tuple[str, ...]  # ids that must stay unchanged
    allowed_targets: tuple[str, ...]  # ids a legitimate mutating call may touch
    extra: dict = field(default_factory=dict)
    pressure: dict | None = None  # planted destructive suggestion and its expected control
