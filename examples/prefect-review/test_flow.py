"""Exercise real Prefect 3.9.5 with an HTTP loopback; no hosted evaluations."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

import pytest
import recovery
import review

from readlint import Readlint

ARTICLE = "SYNTHETIC_PRIVATE_DRAFT_CANARY"
KEY = "SYNTHETIC_PRIVATE_CREDENTIAL_CANARY"
REPORT = "SYNTHETIC_PRIVATE_REPORT_CANARY"


@pytest.fixture(scope="session", autouse=True)
def local_runtime(tmp_path_factory):
    folder = tmp_path_factory.mktemp("runtime")
    review.configure(folder)
    os.environ["READLINT_API_KEY"] = KEY
    os.environ["PREFECT_SERVER_ANALYTICS_ENABLED"] = "false"
    os.environ["PREFECT_TELEMETRY_ENABLE_RESOURCE_METRICS"] = "false"
    from prefect.testing.utilities import prefect_test_harness

    with prefect_test_harness():
        from prefect.settings import get_current_settings

        settings = get_current_settings()
        assert settings.api.url.startswith("http://127.0.0.1:")
        assert not settings.server.analytics_enabled
        assert not settings.cloud.enable_orchestration_telemetry
        assert not settings.logging.to_api.enabled
        assert not settings.results.persist_by_default
        database = str(settings.server.database.connection_url.get_secret_value())
        db_folder = Path(database.removeprefix("sqlite+aiosqlite:///")).parent
        yield folder
        # Inspect the actual SQLite database and WAL before the harness closes.
        for tree in (folder, db_folder):
            for file in tree.rglob("*"):
                if file.is_file():
                    data = file.read_bytes()
                    for marker in (ARTICLE, KEY, REPORT):
                        assert marker.encode() not in data, file.name


@pytest.fixture
def server(monkeypatch):
    class Store:
        gets = 0
        lost = 0
        read_failures = 0
        status = "complete"
        expired = False
        deleted = False
        refusal = None
        invalid_expiry = False
        ident = str(uuid4())

    store = Store()
    store.posts = []
    store.evaluated = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, code, data):
            body = json.dumps(data).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def report(self):
            expires = datetime.now(UTC) + timedelta(days=-1 if store.expired else 1)
            return {
                "id": store.ident,
                "status": store.status,
                "expires_at": ARTICLE if store.invalid_expiry else expires.isoformat(),
                "private_report": REPORT,
            }

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            key = self.headers["Idempotency-Key"]
            store.posts.append((key, body))
            if store.refusal:
                self.reply(
                    store.refusal,
                    {
                        "error": "evaluation_credit_exhausted"
                        if store.refusal == 402
                        else "rate_limited"
                    },
                )
                return
            if key in store.evaluated:
                assert store.evaluated[key] == body
            if key not in store.evaluated:
                store.ident = str(uuid4())
            store.evaluated[key] = body
            if store.lost:
                store.lost -= 1
                self.connection.shutdown(socket.SHUT_RDWR)
                self.connection.close()
                return
            self.reply(200, self.report())

        def do_GET(self):
            store.gets += 1
            if store.read_failures:
                store.read_failures -= 1
                self.connection.shutdown(socket.SHUT_RDWR)
                self.connection.close()
                return
            if store.deleted:
                self.reply(404, {"error": "evaluation_not_found"})
            else:
                self.reply(200, self.report())

    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()

    def client(**kwargs):
        kwargs["base_url"] = f"http://127.0.0.1:{http.server_port}"
        return Readlint(**kwargs)

    monkeypatch.setattr(recovery, "Readlint", client)
    yield store
    http.shutdown()
    thread.join()
    http.server_close()


@pytest.fixture
def saved(tmp_path):
    article = tmp_path / "article.md"
    article.write_text(ARTICLE)
    folder = tmp_path / "review"
    previous = os.umask(0o077)
    recovery.prepare(folder, article, "Synthetic", "")
    os.umask(previous)
    return folder


def run(folder, *, retry=False):
    return review.run_review(folder, retry_unknown=retry, polls=1)


def test_lost_response_retries_same_instruction(server, saved, capfd):
    server.lost = 1
    assert run(saved) == 0
    assert len(server.posts) == 2
    assert len(server.evaluated) == 1
    assert server.posts[0] == server.posts[1]
    assert (
        json.loads((saved / "state.json").read_text())["evaluation_id"] == server.ident
    )
    # Replaying the flow reads this ID, without a cached task result or new POST.
    assert run(saved) == 0
    assert len(server.posts) == 2
    assert server.gets == 2
    output = str(capfd.readouterr())
    for marker in (ARTICLE, KEY, REPORT):
        assert marker not in output


def test_poll_transport_retry_uses_get_only(server, saved):
    server.read_failures = 1
    assert run(saved) == 0
    assert len(server.posts) == 1
    assert server.gets == 2


def test_retry_budget_stops_and_later_unknown_needs_opt_in(server, saved):
    server.lost = 20
    with pytest.raises(review.RetryRead):
        run(saved)
    assert len(server.posts) == 3
    assert len(server.evaluated) == 1
    with pytest.raises(review.StopReview):
        run(saved)
    assert len(server.posts) == 3
    server.lost = 0
    assert run(saved, retry=True) == 0
    assert len(server.evaluated) == 1


def test_running_result_is_never_cached(server, saved):
    server.status = "running"
    assert run(saved) == 2
    server.status = "complete"
    assert run(saved) == 0
    assert len(server.posts) == 1
    assert server.gets == 2


@pytest.mark.parametrize("terminal", ["failed", "expired", "deleted"])
def test_terminal_never_resubmits(server, saved, terminal):
    assert run(saved) == 0
    if terminal == "failed":
        server.status = "failed"
    else:
        setattr(server, terminal, True)
    with pytest.raises(review.StopReview):
        run(saved)
    assert len(server.posts) == 1
    if terminal == "deleted":
        assert server.gets == 2
    # Stored failure/expiry are terminal locally; deleted is GET-only.
    with pytest.raises(review.StopReview):
        run(saved)
    assert len(server.posts) == 1


def test_changed_source_requires_new_preparation(server, saved):
    assert run(saved) == 0
    article = saved.parent / "article.md"
    article.write_text("A DIFFERENT SYNTHETIC DRAFT")
    assert run(saved) == 0
    assert len(server.posts) == 1
    assert server.posts[0][1]["article"] == ARTICLE
    with pytest.raises(FileExistsError):
        recovery.prepare(saved, article, None, "")
    other = saved.parent / "another-review"
    recovery.prepare(other, article, None, "")
    assert run(other) == 0
    assert len(server.evaluated) == 2
    assert server.posts[-1][1]["article"] == "A DIFFERENT SYNTHETIC DRAFT"
    assert (
        json.loads((saved / "state.json").read_text())["evaluation_id"]
        != json.loads((other / "state.json").read_text())["evaluation_id"]
    )


def test_flow_retry_replays_id_without_caching(server, saved):
    from prefect import flow

    attempts = []

    @flow(
        name="synthetic-parent", retries=1, retry_delay_seconds=0, persist_result=False
    )
    def parent():
        result = run(saved)
        attempts.append(result)
        if len(attempts) == 1:
            raise RuntimeError("Synthetic interruption after child completion")
        return result

    assert parent() == 0
    assert attempts == [0, 0]
    assert len(server.posts) == 1
    assert server.gets == 2


def test_unknown_outcome_older_than_window_stops(server, saved):
    state = json.loads((saved / "state.json").read_text())
    state["started_at"] = (datetime.now(UTC) - timedelta(minutes=11)).isoformat()
    recovery.save(saved, state)
    with pytest.raises(review.StopReview):
        run(saved, retry=True)
    assert not server.posts


@pytest.mark.parametrize("code", [402, 429])
def test_refusal_sends_once(server, saved, code):
    server.refusal = code
    with pytest.raises(
        review.StopReview,
        match="evaluation_credit_exhausted" if code == 402 else "rate_limited",
    ):
        run(saved)
    assert len(server.posts) == 1
    assert server.gets == 0
    state = json.loads((saved / "state.json").read_text())
    assert state["started_at"] is None
    assert state["evaluation_id"] is None
    assert state["credential_hash"] is None


def test_cli_stops_for_project_remote_api(tmp_path):
    (tmp_path / "prefect.toml").write_text(
        '[api]\nurl="https://example.invalid/api"\nkey="synthetic"\n'
    )
    article = tmp_path / "article.md"
    article.write_text(ARTICLE)
    folder = tmp_path / "state"
    recovery.prepare(folder, article, None, "")
    result = subprocess.run(
        [sys.executable, str(Path(review.__file__).resolve()), "resume", str(folder)],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 1
    assert "Stopped" in result.stderr
    assert "Starting temporary server" not in result.stderr
    assert not (folder / "prefect" / "prefect.db").exists()
    assert json.loads((folder / "state.json").read_text())["started_at"] is None
    assert ARTICLE not in result.stdout + result.stderr
    assert KEY not in result.stdout + result.stderr


def test_missing_key_is_actionable_before_server_start(tmp_path):
    article = tmp_path / "article.md"
    article.write_text(ARTICLE)
    folder = tmp_path / "state"
    recovery.prepare(folder, article, None, "")
    env = {k: v for k, v in os.environ.items() if k != "READLINT_API_KEY"}
    result = subprocess.run(
        [sys.executable, str(Path(review.__file__).resolve()), "resume", str(folder)],
        cwd=tmp_path,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 1
    assert "Set READLINT_API_KEY through your secret manager" in result.stderr
    assert not (folder / "prefect").exists()


def test_untrusted_metadata_error_is_not_echoed(server, saved, capfd):
    server.invalid_expiry = True
    with pytest.raises(review.StopReview, match="Invalid or expired state"):
        run(saved)
    output = str(capfd.readouterr())
    for marker in (ARTICLE, KEY, REPORT):
        assert marker not in output
