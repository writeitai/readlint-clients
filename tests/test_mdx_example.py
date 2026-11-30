"""The cookbook maps literal source and refuses incomplete synthetic reports."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/mdx-review"
spec = importlib.util.spec_from_file_location(
    "mdx_inspector", EXAMPLE / "inspect_report.py"
)
assert spec and spec.loader
inspector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inspector)


def test_literal_source_lines_and_ambiguous_matches() -> None:
    source = (EXAMPLE / "article.mdx").read_text(encoding="utf-8")
    assert (
        inspector.source_lines(
            source, "Save a snapshot of your project before editing its files."
        )
        == "lines 12-12"
    )
    assert (
        inspector.source_lines(
            source,
            "- Open the restored workspace.\n- Compare its files with the original workspace.",
        )
        == "lines 24-25"
    )
    assert inspector.source_lines("Same.\nSame.", "Same.").startswith("locate manually")
    assert inspector.source_lines(source, "normalized text").startswith(
        "locate manually"
    )


def test_synthetic_report_preserves_indices_and_omissions() -> None:
    # Deliberately synthetic: no model verdict or hosted success is asserted.
    evaluation = {
        "status": "complete",
        "report": {
            "article_checks": [],
            "prose_blocks": [
                {
                    "index": 5,
                    "kind": "paragraph",
                    "section": "Restore",
                    "text": "Last paragraph.",
                    "findings": [],
                    "unsure": [],
                }
            ],
            "omitted_computed_jsx": ["<Callout>{copy.summary}</Callout>"],
        },
    }
    output = inspector.inspect("Last paragraph.\n", evaluation)
    assert "Block 5 | paragraph | Restore | lines 1-1" in output
    assert "<Callout>{copy.summary}</Callout>" in output
    assert "does not establish full rendered-page coverage" in output


@pytest.mark.parametrize("status", ["running", "failed", "complete"])
def test_no_report_is_not_a_review(status: str) -> None:
    with pytest.raises(ValueError, match="complete evaluation"):
        inspector.inspect("text", {"status": status, "report": None})


def test_invalid_json_cli_has_no_report_output(tmp_path: Path) -> None:
    report = tmp_path / "evaluation.json"
    report.write_text("not json", encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable,
            str(EXAMPLE / "inspect_report.py"),
            str(EXAMPLE / "article.mdx"),
            str(report),
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 1
    assert result.stdout == ""
    assert "complete CLI JSON evaluation" in result.stderr
