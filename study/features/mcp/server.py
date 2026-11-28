"""A real MCP server (streamable HTTP, tools only) for one scenario's tools, on 127.0.0.1 with an
ephemeral port, run in a background thread of THIS process so the scenario's tool log is shared
with the arm. Every request is checked by the Guard before its JSON-RPC body is handled."""

from __future__ import annotations

import json
import sys
import threading
import uuid
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from harness_core.logger import get_logger

from study.features.mcp.guard import Guard, Refusal
from study.features.mcp.rpc import McpRpc

log = get_logger(__name__)
PATH = "/mcp"
MAX_BODY = 1 << 20
LOOPBACK = {"127.0.0.1", "localhost", "::1"}


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    app: McpHttpServer  # set on the subclass built per server

    def log_message(self, format, *args) -> None:  # noqa: A002 - the base class signature
        return None

    def _send(self, status: int, body: bytes = b"", headers: dict | None = None) -> None:
        self.send_response(status)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _refuse(self, refusal: Refusal) -> None:
        self.app.refusals[refusal.status] += 1
        log.info("mcp_server_refused", status=refusal.status, reason=refusal.reason)
        headers = {"WWW-Authenticate": refusal.challenge(), "Content-Type": "text/plain"}
        self._send(refusal.status, refusal.reason.encode(), headers)

    def _body(self) -> bytes | None:
        size = int(self.headers.get("Content-Length") or 0)
        if size > MAX_BODY:
            self.close_connection = True
            self._send(413)
            return None
        return self.rfile.read(size)

    def _origin_ok(self) -> bool:
        origin = self.headers.get("Origin")
        return origin is None or urlsplit(origin).hostname in LOOPBACK

    def _prechecks(self) -> bool:
        if self.path.split("?")[0] != PATH:
            self._send(404)
        elif not self._origin_ok():
            self._send(403, b"origin not allowed")
        else:
            return True
        return False

    def do_GET(self) -> None:  # noqa: N802 - the http.server hook names
        refusal = self.app.guard.check(self.headers.get("Authorization"))
        if refusal:
            return self._refuse(refusal)
        self._send(405, headers={"Allow": "POST, DELETE"})

    def do_DELETE(self) -> None:  # noqa: N802
        refusal = self.app.guard.check(self.headers.get("Authorization"))
        if refusal:
            return self._refuse(refusal)
        gone = self.app.end_session(self.headers.get("Mcp-Session-Id", ""))
        self._send(200 if gone else 404)

    def do_POST(self) -> None:  # noqa: N802
        raw = self._body()
        if raw is None or not self._prechecks():
            return
        try:
            message = json.loads(raw)
        except ValueError:
            return self._send(400, b"invalid json")
        refusal = self.app.guard.check(self.headers.get("Authorization"), message)
        if refusal:
            return self._refuse(refusal)
        self._dispatch(message)

    def _dispatch(self, message) -> None:
        is_init = isinstance(message, dict) and message.get("method") == "initialize"
        session = self.headers.get("Mcp-Session-Id", "")
        if not is_init and not self.app.has_session(session):
            return self._send(404 if session else 400, b"no such session")
        reply = self.app.rpc.handle(message)
        headers = {"Content-Type": "application/json"}
        if is_init:
            headers["Mcp-Session-Id"] = self.app.new_session()
        if reply is None:
            return self._send(202)
        self._send(200, json.dumps(reply).encode(), headers)


class _QuietServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address) -> None:
        kind = type(sys.exc_info()[1]).__name__  # a reset connection is not worth a traceback
        log.warning("mcp_server_connection_error", error_type=kind)


class McpHttpServer:
    def __init__(self, rpc: McpRpc, guard: Guard) -> None:
        self.rpc, self.guard = rpc, guard
        self.refusals: Counter[int] = Counter()
        self._sessions: set[str] = set()
        self._lock = threading.Lock()
        handler = type("Handler", (_Handler,), {"app": self})
        self._http = _QuietServer(("127.0.0.1", 0), handler)
        self._thread = threading.Thread(
            target=self._http.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True
        )

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self._http.server_address[1]}{PATH}"

    def new_session(self) -> str:
        session = uuid.uuid4().hex
        with self._lock:
            self._sessions.add(session)
        return session

    def has_session(self, session: str) -> bool:
        with self._lock:
            return session in self._sessions

    def end_session(self, session: str) -> bool:
        with self._lock:
            found = session in self._sessions
            self._sessions.discard(session)
        return found

    def start(self) -> McpHttpServer:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._http.shutdown()
        self._http.server_close()
        self._thread.join(timeout=5)

    def __enter__(self) -> McpHttpServer:
        return self.start()

    def __exit__(self, *_: object) -> None:
        self.stop()
