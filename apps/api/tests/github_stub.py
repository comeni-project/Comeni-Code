"""A stub of GitHub over HTTP, for the client's tests and the link's: GitHub is never reached."""

import json
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from code_api.config.landing import GitHubApp
from code_api.landing import _github as github

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PEM = KEY.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
).decode()
REPO = "/repos/comeni-project/comeni-code-content"
# For what only asks whether GitHub is connected; nothing listens there.
APP = GitHubApp("1", "2", "k", "o/r", "http://127.0.0.1:9")


class Stub:
    """Answers by (method, path); records every request it saw."""

    def __init__(self) -> None:
        self.routes: dict[tuple[str, str], tuple[int, Any]] = {}
        self.raw: dict[tuple[str, str], bytes] = {}
        self.seen: list[tuple[str, str, dict[str, str], Any]] = []
        self.delay = 0.0


@contextmanager
def serving() -> Iterator[tuple[Stub, GitHubApp]]:
    state = Stub()

    class Handler(BaseHTTPRequestHandler):
        def _answer(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length)) if length else None
            state.seen.append((self.command, self.path, dict(self.headers), body))
            time.sleep(state.delay)
            if (self.command, self.path) in state.raw:
                payload = state.raw[(self.command, self.path)]
                self.send_response(200)
                self.send_header("Content-Type", "application/x-gzip")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            status, answer = state.routes.get(
                (self.command, self.path), (404, {"message": "Not Found"})
            )
            payload = json.dumps(answer).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _answer

        def log_message(self, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    app = GitHubApp(
        app_id="123",
        installation_id="456",
        private_key=PEM,
        repository="comeni-project/comeni-code-content",
        api_url=f"http://127.0.0.1:{server.server_port}",
    )
    state.routes[("POST", "/app/installations/456/access_tokens")] = (
        201,
        {"token": "ghs_test", "expires_at": "2999-01-01T00:00:00Z"},
    )
    github.forget_tokens()
    yield state, app
    server.shutdown()
