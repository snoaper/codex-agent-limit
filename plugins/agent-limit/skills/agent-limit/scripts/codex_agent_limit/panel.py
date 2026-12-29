"""Short-lived loopback editor for one specific project."""

from __future__ import annotations

import html
import json
import secrets
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.resources import files
from threading import Thread
from pathlib import Path

from .config import ConfigError, Project


class Panel(HTTPServer):
    def __init__(self, project: Project):
        self.project = project
        self.route = "/" + secrets.token_urlsafe(32)
        self.finished = False
        self.message = ""
        self.nonce = secrets.token_urlsafe(24)
        root = project.path.parent.parent
        display = str(root)
        if root.is_relative_to(Path.home()):
            display = str(Path("~") / root.relative_to(Path.home()))
        self.page = (
            files(__package__)
            .joinpath("panel.html")
            .read_text(encoding="utf-8")
            .replace("{{nonce}}", self.nonce)
            .replace("{{limit}}", json.dumps(project.limit))
            .replace("{{project}}", html.escape(display))
            .encode()
        )
        super().__init__(("127.0.0.1", 0), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.url = f"http://{self.host}{self.route}"
        self.timeout = 0.5

    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(4)
        return sock, addr


class Handler(BaseHTTPRequestHandler):
    server: Panel

    def log_message(self, *args):
        # Do not log private panel URLs.
        pass

    def respond(self, status: int, body: bytes = b"", mime: str = "text/plain"):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
            f"script-src 'nonce-{self.server.nonce}'; style-src 'nonce-{self.server.nonce}'; "
            "connect-src 'self'; form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        return (
            self.headers.get("Host") == self.server.host
            and self.path == self.server.route
            and not self.server.finished
        )

    def do_GET(self):
        if self.allowed():
            self.respond(200, self.server.page, "text/html")
        else:
            self.respond(404)

    def do_POST(self):
        if (
            not self.allowed()
            or self.headers.get("Origin") != "http://" + self.server.host
            or self.headers.get("Content-Type") != "application/json"
        ):
            return self.respond(403)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 128:
                raise ValueError
            payload = json.loads(self.rfile.read(length))
            if payload == {"cancel": True}:
                message = "Cancelled. No settings changed."
            elif isinstance(payload, dict) and payload.keys() == {"limit"}:
                limit = payload["limit"]
                changed = self.server.project.save(limit)
                message = (
                    "Default restored."
                    if limit is None
                    else f"Saved a limit of {limit} concurrent subagents."
                )
                message += " Start a new Codex thread to use this setting."
                if not changed:
                    message = "The project already had this setting."
            else:
                raise ValueError
        except ConfigError as exc:
            return self.respond(409, str(exc).encode())
        except ValueError:
            return self.respond(400, b"Invalid request.")
        except OSError:
            return self.respond(500, b"Could not save. Check project permissions.")
        self.server.message = message
        self.server.finished = True
        self.respond(200, message.encode())


def launch(project: Project, open_browser: bool, timeout: int = 600):
    with Panel(project) as server:
        print(f"Project: {project.path.parent.parent}")
        print(
            f"Local panel (expires in {timeout // 60} minutes): {server.url}",
            flush=True,
        )
        if open_browser:
            Thread(target=webbrowser.open, args=(server.url,), daemon=True).start()
        end = time.monotonic() + timeout
        while not server.finished and time.monotonic() < end:
            server.handle_request()
        print(server.message or "Expired. No settings changed.")
