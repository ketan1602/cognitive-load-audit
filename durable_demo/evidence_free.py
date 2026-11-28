"""The content-free check over what the engine holds for one run: its run, step, wait, signal
and outbox (audit event) rows, read through the store API. Beyond the engine's own guard
(`assert_content_free`), no distinctive piece of the task, a prompt or a tool output may appear."""

import json
from dataclasses import asdict

from harness_core.engine import ContentRejected, assert_content_free

from .outcome import read_history

NEEDLE_MIN, NEEDLE_LEN = 24, 60


def engine_rows(rt, run_id: str) -> dict[str, list[dict]]:
    engine, store = rt.engine, rt.store
    wait = engine.get_wait(run_id)
    return {
        "runs": [asdict(engine.get_run(run_id))],
        "steps": [asdict(s) for s in engine.list_steps(run_id)],
        "waits": [asdict(wait)] if wait else [],
        "signals": [asdict(s) for s in store.list_signals(run_id)],
        "outbox": [e for e in store.outbox_pending() if e.get("run_id") == run_id],
    }


def needles(store, run_id: str) -> list[str]:
    """Openings of every message the run holds (task, prompts, tool outputs, replies)."""
    _, messages = read_history(store, run_id)
    texts = [str(m.get("content") or "") for m in messages]
    return sorted({t[:NEEDLE_LEN] for t in texts if len(t) >= NEEDLE_MIN})


def _appears(needle: str, text: str) -> bool:
    """Rows are scanned as JSON text, where a newline or quote in the needle is escaped."""
    return needle in text or json.dumps(needle, ensure_ascii=False)[1:-1] in text


def check_content_free(rt, files) -> dict:
    rows = engine_rows(rt, files.run_id)
    try:
        for kind, items in rows.items():
            assert_content_free(items, kind)
        guard = "passed"
    except ContentRejected as exc:
        guard = f"failed: {exc}"
    text = json.dumps(rows, default=str, ensure_ascii=False)
    found = [n for n in needles(files.checkpoints(), files.run_id) if _appears(n, text)]
    return {
        "assert_content_free": guard,
        "rows_scanned": {kind: len(items) for kind, items in rows.items()},
        "needles_checked": len(needles(files.checkpoints(), files.run_id)),
        "content_found_in_rows": len(found),
        "content_free": guard == "passed" and not found,
    }
