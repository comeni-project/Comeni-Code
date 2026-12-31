"""A stand-in for GitHub's API, for the release's scripts: each path's answer, given by a test."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any
from urllib.parse import urlsplit


class GitHub:
    """`answers` by path under the repository; None, or a path not there, is a server that fails."""

    def __init__(self) -> None:
        self.answers: dict[str, Any] = {"releases": [], "tags": []}
        self.asked: list[str] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                outer.asked.append(self.path)
                answer = outer.answers.get(urlsplit(self.path).path.removeprefix("/repos/o/r/"))
                self.send_response(500 if answer is None else 200)
                self.end_headers()
                self.wfile.write(json.dumps(answer).encode())

            def log_message(self, format: str, *args: Any) -> None:
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @property
    def env(self) -> dict[str, str]:
        url = f"http://127.0.0.1:{self.server.server_port}"
        return {"GITHUB_API_URL": url, "GITHUB_REPOSITORY": "o/r"}
