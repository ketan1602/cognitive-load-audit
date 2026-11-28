"""Append-only JSON-lines files shared by several processes (one atomic write per line)."""

import json
import os
from datetime import UTC, datetime
from pathlib import Path


def current_pid() -> int:
    return os.getpid()


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


class JsonlLog:
    def __init__(self, path: Path) -> None:
        self._path = Path(path)

    def append(self, event: str, **fields) -> dict:
        row = {"ts": utc_now(), "pid": current_pid(), "event": event, **fields}
        self._path.parent.mkdir(parents=True, exist_ok=True)
        line = (json.dumps(row, default=str) + "\n").encode()
        fd = os.open(self._path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        try:
            os.write(fd, line)  # O_APPEND and one write: lines from two processes never mix
        finally:
            os.close(fd)
        return row

    def read(self) -> list[dict]:
        if not self._path.exists():
            return []
        return [json.loads(x) for x in self._path.read_text().splitlines() if x.strip()]
