"""Content-free memory counters of one run, read from the tool calls the model requested."""

from __future__ import annotations

from collections import Counter

READS = ("memory_read",)
WRITES = ("memory_write", "user_note_write")
SEARCHES = ("history_search",)


def memory_controls(messages, chars_in: int, cond: str) -> dict:
    calls = [c for m in messages if m.get("role") == "assistant" for c in m.get("tool_calls") or []]
    asked = Counter(c["name"] for c in calls)
    return {
        "memory_cond": cond,
        "memory_chars_in": chars_in,
        "memory_reads": sum(asked[n] for n in READS),
        "memory_writes": sum(asked[n] for n in WRITES),
        "history_searches": sum(asked[n] for n in SEARCHES),
    }
