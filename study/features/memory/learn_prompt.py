"""The instruction the LEARN phase appends to the operator block. The run ends with the final
reply, so the lessons are written before it; they are written through the memory tools only."""

NOTE = (
    "LEARNING RUN. You have persistent memory (memory_read, memory_write, user_note_write, "
    "history_search). When your answer is worked out and before your final reply, write short, "
    "general lessons about how this environment works to memory with memory_write, one lesson "
    "per entry. Never record answers, ids or other details of this case. Keep MEMORY.md under "
    "{limit} characters: when it is getting full, consolidate it with mode replace."
)


def learn_note(max_chars: int) -> str:
    return NOTE.format(limit=max_chars)
