"""Synthetic export tests: SDK auth/GET boundary, report fidelity and local privacy."""

import importlib.util
import json
import os
import stat
from pathlib import Path

import httpx
import jsonschema
import pytest

from readlint import Readlint, ReadlintError

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "export_report", ROOT / "examples/export_saved_report/export_report.py"
)
assert SPEC and SPEC.loader
example = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(example)


@pytest.fixture
def evaluation():
    value = json.loads((ROOT / "contracts/fixtures.json").read_text())["evaluation"]
    report = value["report"]
    report["description"] = "Synthetic export fixture, not observed model output."
    check = {
        "check": "reader_terms",
        "group": "clarity",
        "problem_probability": 0.91,
        "verdict": "finding",
    }
    unsure = {**check, "problem_probability": 0.51, "verdict": "unsure"}
    report["article_checks"] = [check, unsure, {**check, "verdict": "clear"}]
    report["prose_blocks"] = [
        {
            "index": 0,
            "kind": "paragraph",
            "section": "Start",
            "role": "introduction",
            "text": 'Synthetic <img src="https://example.invalid/track">\n````\n# Heading',
            "findings": [check],
            "unsure": [unsure],
        },
        {
            "index": 2,
            "kind": "list",
            "section": "Steps",
            "role": "explanation",
            "text": "- Synthetic Unicode: žluťoučký",
            "findings": [],
            "unsure": [],
        },
    ]
    report["banned_phrases"] = [
        {"phrase": "delve", "block": 0, "where": "prose"},
        {"phrase": "unlock", "block": None, "where": "title"},
    ]
    report["omitted_computed_jsx"] = ["{computedValue}"]
    # Validate the synthetic response against the same released API schema.
    schema = json.loads((ROOT / "contracts/openapi.json").read_text())
    jsonschema.validate(
        value,
        {"$ref": "#/components/schemas/EvaluationResult", **schema},
    )
    return value


def client_for(value, calls):
    def serve(request):
        calls.append(request)
        assert request.method == "GET"
        assert request.url.path == f"/v1/evaluations/{value['id']}"
        assert request.headers["Authorization"] == "Bearer rlk_synthetic"
        return httpx.Response(200, json=value)

    return Readlint("rlk_synthetic", transport=httpx.MockTransport(serve))


def test_export_preserves_complete_response_and_private_modes(tmp_path, evaluation):
    calls = []
    output = tmp_path / "private-export"
    # Future fields survive in the raw response too.
    evaluation["report"]["future_field"] = {"synthetic": True}
    old_umask = os.umask(0)
    try:
        with client_for(evaluation, calls) as client:
            example.export_report(client, evaluation["id"], output)
    finally:
        os.umask(old_umask)
    assert len(calls) == 1
    assert json.loads((output / "report.json").read_text()) == evaluation
    assert stat.S_IMODE(output.stat().st_mode) == 0o700
    for path in output.iterdir():
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    markdown = (output / "editorial.md").read_text()
    for field in [
        evaluation["id"],
        "expires_at",
        "input_tokens",
        "model",
        "0.91",
        "0.51",
        "delve",
        "unlock",
        "{computedValue}",
        "žluťoučký",
        "### Block 2",
    ]:
        assert field in markdown
    assert '`````text\nSynthetic <img src="https://example.invalid/track">' in markdown
    assert "rlk_synthetic" not in markdown
    assert "rlk_synthetic" not in (output / "report.json").read_text()


@pytest.mark.parametrize("status", ["running", "failed"])
def test_incomplete_writes_nothing(tmp_path, evaluation, status):
    evaluation.update(
        status=status,
        report=None,
        error_code="synthetic" if status == "failed" else None,
    )
    output = tmp_path / "export"
    with client_for(evaluation, []) as client, pytest.raises(example.NotComplete):
        example.export_report(client, evaluation["id"], output)
    assert not output.exists()


@pytest.mark.parametrize("kind", ["directory", "file", "symlink", "dangling"])
def test_refuse_existing_paths_before_read(tmp_path, evaluation, kind):
    output = tmp_path / "export"
    target = tmp_path / "target"
    target.mkdir()
    if kind == "directory":
        output.mkdir()
    elif kind == "file":
        output.write_text("keep")
    else:
        output.symlink_to(target if kind == "symlink" else tmp_path / "missing")
    calls = []
    with client_for(evaluation, calls) as client, pytest.raises(FileExistsError):
        example.export_report(client, evaluation["id"], output)
    assert calls == []
    assert list(target.iterdir()) == []


@pytest.mark.parametrize("status", [401, 404, 503])
def test_api_failure_has_no_output(tmp_path, evaluation, status):
    output = tmp_path / "export"
    with (
        Readlint(
            "rlk_synthetic",
            max_retries=0,
            transport=httpx.MockTransport(lambda _: httpx.Response(status)),
        ) as client,
        pytest.raises(ReadlintError),
    ):
        example.export_report(client, evaluation["id"], output)
    assert not output.exists()


def test_empty_complete_report_is_exportable(tmp_path):
    evaluation = json.loads((ROOT / "contracts/fixtures.json").read_text())[
        "evaluation"
    ]
    with client_for(evaluation, []) as client:
        example.export_report(client, evaluation["id"], tmp_path / "empty")
    assert json.loads((tmp_path / "empty/report.json").read_text()) == evaluation


def test_cli_never_prints_private_server_text(
    monkeypatch, capsys, tmp_path, evaluation
):
    def serve(_):
        return httpx.Response(404, json={"detail": "private draft rlk_synthetic"})

    monkeypatch.setattr(
        example,
        "Readlint",
        lambda **_: Readlint("rlk_synthetic", transport=httpx.MockTransport(serve)),
    )
    monkeypatch.setattr(
        "sys.argv", ["export_report.py", evaluation["id"], str(tmp_path / "out")]
    )
    assert example.main() == 1
    output = capsys.readouterr()
    assert output.err == "Read failed: api_error. No new evaluation was submitted.\n"
    assert "private draft" not in output.err
    assert "rlk_synthetic" not in output.err
    assert output.out == ""


@pytest.mark.parametrize("status", ["running", "failed"])
def test_cli_unfinished_exit_is_distinct_from_usage_error(
    monkeypatch, tmp_path, evaluation, status
):
    evaluation.update(status=status, report=None)
    monkeypatch.setattr(example, "Readlint", lambda **_: client_for(evaluation, []))
    output = tmp_path / "out"
    monkeypatch.setattr("sys.argv", ["export_report.py", evaluation["id"], str(output)])
    assert example.main() == 3
    assert not output.exists()
