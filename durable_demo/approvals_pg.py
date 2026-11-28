"""The engine's Approvals port on a table, so a decision made by one process is seen by another.

The engine only needs `ask` and `status`; `resolve` is how the `decide` process writes the
decision (it plays the part of the approvals service in front of the engine). Rows hold ids, the
decision and the approver id: no task text, no tool arguments."""

import uuid

from harness_core.engine.ports import ApprovalStatus
from harness_core.engine.stores.postgres import PgBase

from .errors import DemoError

_SCHEMA = """
CREATE TABLE IF NOT EXISTS demo_approvals (
  request_id text PRIMARY KEY, run_id text NOT NULL, actor text NOT NULL,
  action_ref text NOT NULL, idempotency_key text NOT NULL UNIQUE,
  decision text NOT NULL DEFAULT 'pending', approver text,
  asked_at double precision NOT NULL, decided_at double precision)"""
_ASK = """
INSERT INTO demo_approvals (request_id, run_id, actor, action_ref, idempotency_key, asked_at)
VALUES (%s, %s, %s, %s, %s, engine_now()) ON CONFLICT (idempotency_key) DO NOTHING"""
_FIND = "SELECT request_id FROM demo_approvals WHERE idempotency_key = %s"
_STATUS = "SELECT decision, approver FROM demo_approvals WHERE request_id = %s"
_RESOLVE = """
UPDATE demo_approvals SET decision = %s, approver = %s, decided_at = engine_now()
WHERE request_id = %s AND decision = 'pending' RETURNING request_id"""
_DECISIONS = ("approved", "denied")


class PgApprovals(PgBase):
    def ensure_schema(self) -> None:
        self._one(_SCHEMA)

    def server_version(self) -> str:
        return self._one("SELECT version() AS v")["v"]

    def ask(
        self, run_id: str, actor: str, action_ref: str, idempotency_key: str | None = None
    ) -> str:
        key = idempotency_key or uuid.uuid4().hex
        self._one(_ASK, (f"req-{uuid.uuid4().hex[:16]}", run_id, actor, action_ref, key))
        return self._one(_FIND, (key,))["request_id"]

    def status(self, request_id: str) -> ApprovalStatus:
        row = self._one(_STATUS, (request_id,))
        if row is None:
            raise KeyError(request_id)
        return ApprovalStatus(row["decision"], row["approver"])

    def resolve(self, request_id: str, decision: str, approver: str | None = None) -> None:
        if decision not in _DECISIONS:
            raise DemoError(f"decision must be one of {_DECISIONS}")
        if self._one(_RESOLVE, (decision, approver, request_id)) is None:
            raise DemoError("the request is unknown or already decided")
