"""A private, restartable evaluation using readlint 0.8.0 (macOS/Linux)."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import stat
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from readlint import Readlint, ReadlintError

# Keep unknown-outcome retries close to the first send, well inside retention.
UNKNOWN_RETRY_SECONDS = 600


class SafeStateError(ValueError):
    """A fixed operator-facing message, safe to print without private data."""


def save(folder: Path, state: dict[str, Any]) -> None:
    """Replace only after flushing the next complete snapshot to disk."""
    temporary = folder / "state.next"
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as output:
        json.dump(state, output, ensure_ascii=False, indent=2)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, folder / "state.json")
    fd = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def prepare(folder: Path, article: Path, title: str | None, description: str) -> None:
    # Read before making the directory; an invalid source cannot leave empty state.
    request = {
        "article": article.read_text(encoding="utf-8"),
        "title": title,
        "description": description,
    }
    folder.mkdir(mode=0o700)  # exclusive; never replace an earlier instruction
    save(
        folder,
        {
            "request": request,
            "key": str(uuid4()),
            "started_at": None,
            "credential_hash": None,
            "evaluation_id": None,
            "evaluation": None,
        },
    )


def timestamp(value: str) -> float:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise SafeStateError("The saved timestamp must include a timezone.")
    return parsed.timestamp()


def record(folder: Path, state: dict[str, Any], evaluation: dict[str, Any]) -> None:
    evaluation_id = str(UUID(evaluation["id"]))
    if state["evaluation_id"] and state["evaluation_id"] != evaluation_id:
        raise SafeStateError(
            "Response ID differs from saved ID; keep state and reconcile."
        )
    if evaluation["status"] not in {"running", "complete", "failed"}:
        raise SafeStateError("Unknown evaluation status; keep state and reconcile.")
    timestamp(evaluation["expires_at"])
    state["evaluation_id"] = evaluation_id
    state["evaluation"] = evaluation
    save(folder, state)


def resume(folder: Path, *, retry_unknown: bool, polls: int) -> int:
    metadata = folder.lstat()
    if not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != os.getuid():
        raise SafeStateError("Use your own real state directory, not a symlink.")
    if stat.S_IMODE(metadata.st_mode) != 0o700:
        raise SafeStateError("The state directory must have mode 0700.")
    fd = os.open(folder / "lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SafeStateError(
                "Another resume is running for this directory."
            ) from None
        saved = folder / "state.json"
        info = saved.lstat()
        if not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600:
            raise SafeStateError("state.json must be a regular mode-0600 file.")
        state = json.loads(saved.read_text(encoding="utf-8"))
        # A crash may leave the flushed next snapshot. Never discard it blindly.
        if (folder / "state.next").exists():
            raise SafeStateError(
                "state.next remains: compare snapshots privately before recovery."
            )
        key = os.environ.get("READLINT_API_KEY")
        if not key:
            raise SafeStateError("Set READLINT_API_KEY through your secret manager.")
        credential_hash = hashlib.sha256(key.encode()).hexdigest()
        if state["credential_hash"] not in {None, credential_hash}:
            raise SafeStateError(
                "API key changed; reconcile with the original account first."
            )
        # Bind origin too: this example always uses production, ignoring SDK env override.
        with Readlint(
            api_key=key, base_url="https://api.readlint.com", timeout=120, max_retries=0
        ) as client:
            return recover(client, folder, state, credential_hash, retry_unknown, polls)


def recover(
    client: Readlint,
    folder: Path,
    state: dict[str, Any],
    credential_hash: str,
    retry_unknown: bool,
    polls: int,
) -> int:
    evaluation = state["evaluation"]
    if evaluation and timestamp(evaluation["expires_at"]) <= time.time():
        raise SafeStateError(
            "Saved report expired. No POST sent; reconcile before a new instruction."
        )
    if evaluation and evaluation["status"] == "failed":
        print(
            "Saved evaluation failed. No retry or new evaluation sent.", file=sys.stderr
        )
        return 1
    if not state["evaluation_id"]:
        was_unknown = state["started_at"] is not None
        if was_unknown:
            age = time.time() - timestamp(state["started_at"])
            if not 0 <= age < UNKNOWN_RETRY_SECONDS:
                raise SafeStateError(
                    "Unknown outcome is too old. Reconcile in the app; no POST sent."
                )
            if not retry_unknown:
                raise SafeStateError(
                    "Unknown outcome. Reconcile recent reports first; see --retry-unknown."
                )
        else:
            state["started_at"] = datetime.now(UTC).isoformat()
            state["credential_hash"] = credential_hash
            save(folder, state)  # durable before a possibly accepted POST
        try:
            result = client.evaluate(**state["request"], idempotency_key=state["key"])
        except ReadlintError as error:
            if error.evaluation_id:
                state["evaluation_id"] = str(UUID(error.evaluation_id))
                save(
                    folder, state
                )  # future invocations GET only, including failed POST
            elif not was_unknown and error.status in {401, 402, 403, 413, 422, 429}:
                # A refused FIRST attempt was not admitted. Never clear an earlier
                # unknown outcome (e.g. a lost response followed by revoked auth).
                state["started_at"] = None
                state["credential_hash"] = None
                save(folder, state)
            raise
        record(folder, state, dict(result))
    # The first GET reconciles even a saved complete result (deleted/expired remotely?).
    for attempt in range(polls):
        if attempt:
            time.sleep(2)
        result = client.get_evaluation(state["evaluation_id"])
        record(folder, state, dict(result))
        if timestamp(result["expires_at"]) <= time.time():
            raise SafeStateError(
                "Report expired. No POST sent; reconcile before a new instruction."
            )
        if result["status"] == "failed":
            print(
                "Evaluation failed. Private details saved; no resubmission.",
                file=sys.stderr,
            )
            return 1
        if result["status"] == "complete":
            print("Complete. Report saved privately in state.json.")
            return 0
    print("Still running. State saved; run resume again to read this ID.")
    return 2
