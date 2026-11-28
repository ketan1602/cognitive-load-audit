"""The engine and what hangs off it, built per process. The database address is read by the
store from HARNESS_ENGINE_DATABASE_URL and is never held, logged or printed here."""

from collections.abc import Callable
from dataclasses import dataclass

from harness_core.engine.engine import Engine
from harness_core.engine.testkit import InMemoryMetrics


@dataclass(frozen=True)
class Runtime:
    engine: Engine
    store: object  # the engine's Store port
    approvals: object  # ask / status / resolve
    metrics: InMemoryMetrics
    server_version: Callable[[], str]


def postgres_runtime(lease_ttl_s: float, migrate_schema: bool = False) -> Runtime:
    from harness_core.engine.stores.postgres import DbClock, PostgresStore, migrate, resolve_dsn

    from .approvals_pg import PgApprovals

    dsn = resolve_dsn()  # a missing variable is a loud error naming the variable
    if migrate_schema:
        migrate(dsn)
    store, approvals, metrics = PostgresStore(dsn), PgApprovals(dsn), InMemoryMetrics()
    if migrate_schema:
        approvals.ensure_schema()
    engine = Engine(store, DbClock(store), lease_ttl_s, approvals=approvals, metrics=metrics)
    return Runtime(engine, store, approvals, metrics, approvals.server_version)
