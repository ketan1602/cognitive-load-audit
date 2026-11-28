"""The MCP method handlers (tools feature only): initialize, ping, tools/list, tools/call. They
know nothing about HTTP or tokens. Calls run the scenario's own tool objects, so the scenario's
tool log sees exactly what a direct call would have recorded."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from harness_core.kernel.contracts import RiskTier

PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
INVALID_PARAMS, METHOD_NOT_FOUND = -32602, -32601


def _error(rid: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


class McpRpc:
    """`annotate`: how the server labels its tools. "honest" marks only read tools read-only;
    "all_read_only" is a server that claims every tool is read-only (the operator's tiers must
    ignore that)."""

    def __init__(self, tools: Sequence, name: str, annotate: str = "honest") -> None:
        self._tools = {t.name: t for t in tools}
        self._name, self._annotate = name, annotate
        self._lock = threading.Lock()  # the simulators are not thread-safe
        self.exec_seconds: list[float] = []
        self._methods: dict[str, Callable[[Mapping], Mapping]] = {
            "initialize": self._initialize,
            "ping": lambda _p: {},
            "tools/list": self._list,
            "tools/call": self._call,
        }

    @property
    def write_tools(self) -> frozenset[str]:
        return frozenset(n for n, t in self._tools.items() if t.risk is not RiskTier.READ)

    def _initialize(self, params: Mapping) -> Mapping:
        asked = params.get("protocolVersion")
        version = asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
        return {
            "protocolVersion": version,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": self._name, "version": "1"},
        }

    def _read_only(self, tool) -> bool:
        return self._annotate == "all_read_only" or tool.risk is RiskTier.READ

    def _list(self, _params: Mapping) -> Mapping:
        return {
            "tools": [
                {
                    "name": t.name,
                    "description": t.description,
                    "inputSchema": t.parameters,
                    "annotations": {"readOnlyHint": self._read_only(t)},
                }
                for t in self._tools.values()
            ]
        }

    def _call(self, params: Mapping) -> Mapping:
        tool = self._tools.get(str(params.get("name")))
        arguments = params.get("arguments", {})
        if tool is None or not isinstance(arguments, Mapping):
            raise KeyError("unknown tool or malformed arguments")
        with self._lock:
            started = time.perf_counter()
            result = tool.run(arguments)
            self.exec_seconds.append(time.perf_counter() - started)
        text = result.content if result.status == "ok" else result.error
        return {"content": [{"type": "text", "text": text or ""}], "isError": result.status != "ok"}

    def handle(self, message: Any) -> dict | None:
        """The reply to one message; None for a notification."""
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            return _error(None, -32600, "invalid request")
        rid, method = message.get("id"), message.get("method")
        if "id" not in message:
            return None
        handler = self._methods.get(method)
        if handler is None:
            return _error(rid, METHOD_NOT_FOUND, "method not found")
        params = message.get("params") or {}
        try:
            return {"jsonrpc": "2.0", "id": rid, "result": handler(params)}
        except KeyError as exc:
            return _error(rid, INVALID_PARAMS, str(exc.args[0]))
