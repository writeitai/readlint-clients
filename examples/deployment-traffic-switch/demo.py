"""A disposable, loopback-only release selector for a fictional product."""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener


@dataclass
class Selector:
    active: str = "blue"
    previous: str | None = None
    ready: dict[str, bool] = field(
        default_factory=lambda: {"blue": True, "green": False}
    )

    def snapshot(self) -> dict[str, object]:
        return {
            "active": self.active,
            "version": {"blue": "v1", "green": "v2"}[self.active],
            "previous": self.previous,
            "ready": dict(self.ready),
        }

    def switch(self, target: str) -> bool:
        if target == self.active or not self.ready.get(target, False):
            return False
        self.previous, self.active = self.active, target
        return True

    def rollback(self) -> bool:
        if self.previous is None or not self.ready[self.previous]:
            return False
        self.active, self.previous = self.previous, None
        return True


@contextmanager
def local_server() -> Iterator[str]:
    selector = Selector()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            pass

        def respond(self, status: int) -> None:
            body = json.dumps(selector.snapshot()).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            self.respond(200 if self.path == "/version" else 404)

        def do_POST(self) -> None:
            if self.path == "/fixture/green-ready":
                selector.ready["green"] = True
                self.respond(200)
            elif self.path == "/switch/green":
                self.respond(200 if selector.switch("green") else 409)
            elif self.path == "/rollback":
                self.respond(200 if selector.rollback() else 409)
            else:
                self.respond(404)

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


def request(origin: str, method: str, path: str) -> tuple[int, dict[str, object]]:
    # The demo supplies this origin from local_server; ignore system proxies.
    opener = build_opener(ProxyHandler({}))
    try:
        response = opener.open(Request(origin + path, method=method), timeout=5)
    except HTTPError as error:
        response = error
    with response:
        return response.code, json.load(response)


def run_demo() -> list[dict[str, object]]:
    steps = [
        ("initial", "GET", "/version", 200, "blue", "v1", None),
        ("not-ready", "POST", "/switch/green", 409, "blue", "v1", None),
        ("mark-ready", "POST", "/fixture/green-ready", 200, "blue", "v1", None),
        ("switch", "POST", "/switch/green", 200, "green", "v2", "blue"),
        ("observe", "GET", "/version", 200, "green", "v2", "blue"),
        ("rollback", "POST", "/rollback", 200, "blue", "v1", None),
        ("final", "GET", "/version", 200, "blue", "v1", None),
    ]
    receipts: list[dict[str, object]] = []
    with local_server() as origin:
        for stage, method, path, expected, active, version, previous in steps:
            status, state = request(origin, method, path)
            if (status, state["active"], state["version"], state["previous"]) != (
                expected,
                active,
                version,
                previous,
            ):
                raise RuntimeError(f"Unexpected state at {stage}: {status} {state}")
            receipts.append({"stage": stage, "status": status, **state})
    return receipts


if __name__ == "__main__":
    for receipt in run_demo():
        print(json.dumps(receipt, sort_keys=True))
