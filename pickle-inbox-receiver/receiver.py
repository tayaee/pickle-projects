#!/usr/bin/env python3
"""Pickle Inbox Receiver.

A small, dependency-free HTTP receiver that lets a remote machine drop files
into a local inbox directory (for example through Tailscale Funnel).

Endpoints are matched by suffix, so the same server works whether it is
published at the Funnel root or under a sub-path such as /pickle-inbox:

    GET  .../health   -> 200 {"ok": true, "dir": "/absolute/path/to/inbox"}
    POST .../upload   -> 200 {"ok": true, "saved": "/absolute/path/to/file", "bytes": 123}

Uploads require an "Authorization: Bearer <PICKLE_TOKEN>" header. The target
file name is read from the ?path= query parameter or the X-Filename header and
is always confined to the inbox directory.

Environment:
    PICKLE_TOKEN       Bearer token required by /upload (required)
    PICKLE_DATA_DIR    Base directory for runtime data (default: ~/pickle-inbox)
    PICKLE_INBOX_DIR   Directory that receives the files (default: $PICKLE_DATA_DIR/inbox)
    PICKLE_BIND_HOSTS  Comma-separated addresses to listen on (default: 127.0.0.1)
    PORT               Listening port (default: 8443)
"""

import hmac
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

TOKEN = os.environ.get("PICKLE_TOKEN", "")
DATA_DIR = Path(os.environ.get("PICKLE_DATA_DIR") or (Path.home() / "pickle-inbox"))
BASE_DIR = Path(os.environ.get("PICKLE_INBOX_DIR") or (DATA_DIR / "inbox")).resolve()
BIND_HOSTS = [
    host.strip()
    for host in os.environ.get("PICKLE_BIND_HOSTS", "127.0.0.1").split(",")
    if host.strip()
]
MAX_BYTES = 100 * 1024 * 1024  # 100 MB upload ceiling


class InboxHandler(BaseHTTPRequestHandler):
    server_version = "PickleInbox/1.0"

    def _send_json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _authorized(self) -> bool:
        provided = self.headers.get("Authorization", "")
        expected = f"Bearer {TOKEN}"
        return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path.endswith("/health"):
            return self._send_json(200, {"ok": True, "dir": str(BASE_DIR)})
        return self._send_json(404, {"ok": False, "error": "not_found"})

    def do_HEAD(self) -> None:
        self.do_GET()

    def do_POST(self) -> None:
        if not self._authorized():
            return self._send_json(401, {"ok": False, "error": "unauthorized"})

        parsed = urlparse(self.path)
        if not parsed.path.endswith("/upload"):
            return self._send_json(404, {"ok": False, "error": "not_found"})

        query = parse_qs(parsed.query)
        relative = (query.get("path") or [self.headers.get("X-Filename", "")])[0].lstrip("/")
        if not relative:
            return self._send_json(400, {"ok": False, "error": "missing_path"})

        target = (BASE_DIR / relative).resolve()
        if target == BASE_DIR or BASE_DIR not in target.parents:
            return self._send_json(403, {"ok": False, "error": "invalid_path"})
        if target.is_dir():
            return self._send_json(400, {"ok": False, "error": "invalid_path"})

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self._send_json(400, {"ok": False, "error": "invalid_length"})
        if length <= 0:
            return self._send_json(400, {"ok": False, "error": "empty_body"})
        if length > MAX_BYTES:
            return self._send_json(413, {"ok": False, "error": "payload_too_large"})

        data = self.rfile.read(length)
        if len(data) != length:
            return self._send_json(400, {"ok": False, "error": "incomplete_body"})

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        print(f"[pickle-inbox] saved {target} ({len(data)} bytes)", flush=True)
        return self._send_json(200, {"ok": True, "saved": str(target), "bytes": len(data)})

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write(f"[pickle-inbox] {self.address_string()} {fmt % args}\n")


def main() -> int:
    if not TOKEN:
        sys.stderr.write(
            "PICKLE_TOKEN is not set. Export it or run ./start.sh to generate one.\n"
        )
        return 1

    port = int(os.environ.get("PORT", "8443"))
    BASE_DIR.mkdir(parents=True, exist_ok=True)
    servers = []
    for host in BIND_HOSTS:
        try:
            servers.append(ThreadingHTTPServer((host, port), InboxHandler))
        except OSError as exc:
            sys.stderr.write(f"cannot listen on {host}:{port}: {exc}\n")
    if not servers:
        return 1
    for server in servers:
        print(f"Listening on {server.server_address[0]}:{port} -> {BASE_DIR}", flush=True)
    for server in servers[1:]:
        threading.Thread(target=server.serve_forever, daemon=True).start()
    servers[0].serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
