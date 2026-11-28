"""What the arm records about the MCP path, without content: calls, auth failures, token
exchanges, time spent and the latency the protocol adds over running the tool in-process."""

from __future__ import annotations

import threading
import time
from collections.abc import Sequence
from urllib.parse import parse_qs

import httpx
from harness_core.kernel.auth.exchange import EXCHANGE_GRANT
from harness_core.kernel.mcp import McpClient, McpError
from harness_core.kernel.mcp.errors import CODE_AUTH


class McpMeter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.calls = self.auth_failures = self.exchanges = 0
        self.round_trips: list[float] = []  # seconds, calls that reached the tool
        self.failed_seconds = 0.0

    def completed(self, seconds: float) -> None:
        with self._lock:
            self.calls += 1
            self.round_trips.append(seconds)

    def failed(self, code: int, seconds: float) -> None:
        with self._lock:
            self.calls += 1
            self.failed_seconds += seconds
            self.auth_failures += code == CODE_AUTH

    def count_token_request(self, request: httpx.Request) -> None:
        grant = parse_qs(request.content.decode("ascii", "replace")).get("grant_type", [""])[0]
        if grant == EXCHANGE_GRANT:
            with self._lock:
                self.exchanges += 1

    def overhead_ms_mean(self, executed: Sequence[float]) -> float:
        """Mean (client round trip minus the tool's own run time) over the calls that ran."""
        pairs = list(zip(self.round_trips, executed, strict=False))
        return round(1000 * sum(rt - ex for rt, ex in pairs) / len(pairs), 3) if pairs else 0.0

    def seconds(self) -> float:
        return round(sum(self.round_trips) + self.failed_seconds, 3)


class MeteredClient(McpClient):
    """The kernel client, with every tool call timed and every auth failure counted."""

    def __init__(self, transport, meter: McpMeter, **kw) -> None:
        super().__init__(transport, **kw)
        self._meter = meter

    def call_tool(self, name, arguments, *, timeout=None):
        started = time.perf_counter()
        try:
            result = super().call_tool(name, arguments, timeout=timeout)
        except McpError as exc:
            self._meter.failed(exc.code, time.perf_counter() - started)
            raise
        self._meter.completed(time.perf_counter() - started)
        return result
