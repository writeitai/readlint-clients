"""Exercise the cookbook against disposable Git state; never call production."""

import json
import os
import stat
import subprocess
from pathlib import Path

import pytest

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "git-review"


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def fixture_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "Local fixture")
    git(repo, "config", "user.email", "fixture@example.invalid")
    source = repo / "Release [one] guide.md"
    source.write_text("# A release\n\nOriginal paragraph.\n")
    git(repo, "add", ".")
    git(repo, "-c", "core.hooksPath=/dev/null", "commit", "-qm", "Base")
    return repo, source


def prepare(repo: Path, parent: Path, mode: str, path: str):
    return subprocess.run(
        ["bash", str(EXAMPLE / "prepare.sh"), mode, path, str(parent)],
        cwd=repo,
        capture_output=True,
        check=False,
        text=True,
    )


def snapshot(result):
    assert result.returncode == 0, result.stderr
    state = Path(result.stdout.strip())
    selection = json.loads((state / "selection.json").read_text())
    return state, state / selection["input"]


def test_staged_and_unstaged_are_separate_immutable_private_snapshots(
    fixture_repo, tmp_path
):
    repo, source = fixture_repo
    source.write_bytes(b"# A release\r\n\r\nStaged paragraph.\r\n")
    git(repo, "add", "--", source.name)
    source.write_text("# A release\n\nLater working paragraph.\n")
    staged, staged_input = snapshot(prepare(repo, tmp_path, "staged", source.name))
    working, working_input = snapshot(prepare(repo, tmp_path, "unstaged", source.name))
    assert b"Staged paragraph" in staged_input.read_bytes()
    assert b"\r\n" in staged_input.read_bytes()
    assert "Later working paragraph" in working_input.read_text()
    assert (staged / "key.txt").read_text() != (working / "key.txt").read_text()
    source.write_text("Another edit")
    assert "Another edit" not in working_input.read_text()
    for state in (staged, working):
        assert stat.S_IMODE(state.stat().st_mode) == 0o700
        for path in state.iterdir():
            assert stat.S_IMODE(path.stat().st_mode) == 0o600
    git(repo, "reset", "--hard", "HEAD")
    assert prepare(repo, tmp_path, "unstaged", source.name).returncode != 0
    assert prepare(repo, tmp_path, "staged", source.name).returncode != 0


def test_added_deleted_and_renamed_paths(fixture_repo, tmp_path):
    repo, source = fixture_repo
    added = repo / "New article.mdx"
    added.write_text("# New\n\nA paragraph.\n")
    assert prepare(repo, tmp_path, "unstaged", added.name).returncode != 0
    git(repo, "add", "--", added.name)
    _, copied = snapshot(prepare(repo, tmp_path, "staged", added.name))
    assert copied.suffix == ".mdx"
    assert copied.read_text() == added.read_text()
    added.unlink()
    assert prepare(repo, tmp_path, "unstaged", added.name).returncode != 0
    snapshot(prepare(repo, tmp_path, "staged", added.name))
    git(repo, "add", "--", added.name)
    assert prepare(repo, tmp_path, "staged", added.name).returncode != 0
    git(repo, "mv", "--", source.name, "Renamed article.md")
    snapshot(prepare(repo, tmp_path, "staged", "Renamed article.md"))
    git(repo, "rm", "-f", "--", "Renamed article.md")
    assert prepare(repo, tmp_path, "staged", "Renamed article.md").returncode != 0


def test_rejects_symlinks_unsafe_storage_and_conflicts(fixture_repo, tmp_path):
    repo, source = fixture_repo
    source.write_text("Working paragraph")
    assert prepare(repo, repo / "private", "unstaged", source.name).returncode != 0
    alias = tmp_path / "alias"
    alias.symlink_to(repo, target_is_directory=True)
    assert prepare(repo, alias / "private", "unstaged", source.name).returncode != 0
    assert prepare(repo, tmp_path, "unstaged", "../external.md").returncode != 0
    source.unlink()
    source.symlink_to(EXAMPLE / "article.md")
    assert prepare(repo, tmp_path, "unstaged", source.name).returncode != 0
    git(repo, "add", "--", source.name)
    assert prepare(repo, tmp_path, "staged", source.name).returncode != 0
    source.unlink()
    git(repo, "reset", "--hard", "HEAD")
    git(repo, "checkout", "-b", "other")
    source.write_text("Other branch")
    git(repo, "commit", "-am", "Other")
    git(repo, "checkout", "-")
    source.write_text("First branch")
    git(repo, "commit", "-am", "First")
    subprocess.run(
        ["git", "-C", str(repo), "merge", "other"], capture_output=True, check=False
    )
    assert prepare(repo, tmp_path, "staged", source.name).returncode != 0


def test_send_requires_consent_and_retains_retry_input(fixture_repo, tmp_path):
    repo, source = fixture_repo
    source.write_text("# Release\n\nChanged paragraph.\n")
    state, saved = snapshot(prepare(repo, tmp_path, "unstaged", source.name))
    # Stand-in captures only CLI arguments and snapshot; no network or credentials.
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "uvx"
    stub.write_text(
        "#!/usr/bin/env bash\nset -eu\n"
        'printf "%s\\n" "$@" >> "$CAPTURE/args"\n'
        'cat "$5" >> "$CAPTURE/input"\n'
        '[ "${FAIL:-}" != yes ] || exit 1\n'
        'printf \'{"id":"fixture-only","status":"running"}\\n\'\n'
    )
    stub.chmod(0o700)
    env = {
        **os.environ,
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "CAPTURE": str(tmp_path),
    }

    def send(answer="SEND\n", **changes):
        return subprocess.run(
            ["bash", str(EXAMPLE / "send.sh"), str(state)],
            input=answer,
            text=True,
            capture_output=True,
            check=False,
            env={**env, **changes},
        )

    assert send("no\n").returncode != 0
    assert not (tmp_path / "args").exists()
    assert send(READLINT_BASE_URL="https://different.invalid").returncode != 0
    assert not (tmp_path / "args").exists()
    first = send()
    assert first.returncode == 0, first.stderr
    response = (state / "submission.json").read_bytes()
    source.write_text("Later edit outside snapshot")
    assert send().returncode == 0
    assert send(FAIL="yes").returncode != 0
    assert (state / "submission.json").read_bytes() == response
    args = (tmp_path / "args").read_text().splitlines()
    assert args[:5] == ["--from", "readlint==0.8.0", "readlint", "check", str(saved)]
    assert args[6] == (state / "key.txt").read_text().strip()
    assert args[:8] == args[8:16] == args[16:24]
    original = saved.read_bytes()
    saved.write_text("Changed snapshot")
    assert send().returncode != 0
    saved.write_bytes(original)
    saved.chmod(0o644)
    assert send().returncode != 0


def test_colon_prefixed_name_uses_stage_zero_and_failed_copy_is_removed(
    fixture_repo, tmp_path
):
    repo, _ = fixture_repo
    source = repo / "1:notes.md"
    source.write_text("# Exact named file\n\nStaged paragraph.\n")
    git(repo, "add", "--", source.name)
    parent = tmp_path / "private"
    _, saved = snapshot(prepare(repo, parent, "staged", source.name))
    assert saved.read_bytes() == source.read_bytes()
    existing = set(parent.iterdir())
    source.write_bytes(b"# Broken UTF-8\n\n\xff")
    result = prepare(repo, parent, "unstaged", source.name)
    assert result.returncode != 0
    assert "Choose a UTF-8 file." in result.stderr
    assert "Traceback" not in result.stderr
    assert set(parent.iterdir()) == existing
