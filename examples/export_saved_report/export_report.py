"""Export one existing readlint.com report to a new private local directory."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from uuid import UUID

from readlint import Readlint, ReadlintError
from readlint.types import Evaluation


class NotComplete(ValueError):
    pass


def fenced(value: object, *, source: bool = False) -> str:
    """Keep article HTML, Markdown links and embedded fences inert."""
    text = str(value) if source else json.dumps(value, ensure_ascii=False, indent=2)
    fence = "`" * max(3, 1 + max((len(m) for m in re.findall(r"`+", text)), default=0))
    return f"{fence}{'text' if source else 'json'}\n{text}\n{fence}\n"


def editorial_record(evaluation: Evaluation) -> str:
    report = evaluation["report"]
    if evaluation["status"] != "complete" or report is None:
        raise NotComplete("Only a complete saved report can be exported.")
    parts = [
        "# Private editorial record\n",
        "Keep this file and report.json private. They contain article text.\n",
        "## Evaluation\n",
        fenced({k: v for k, v in evaluation.items() if k != "report"}),
        "## Report metadata\n",
        fenced(
            {
                k: report[k]
                for k in ("title", "description", "model", "input_tokens", "expires_at")
            }
        ),
        "Model probabilities are not measured reader outcomes. Review unsure answers before editing.\n",
        "## Article checks\n",
        fenced(report["article_checks"]),
        "## Passages\n",
    ]
    for block in report["prose_blocks"]:
        parts += [
            f"### Block {block['index']}\n",
            fenced({k: block[k] for k in ("index", "kind", "section", "role")}),
            fenced(block["text"], source=True),
            "#### Findings\n",
            fenced(block["findings"]),
            "#### Unsure\n",
            fenced(block["unsure"]),
            "Editorial decision: _Add your note locally._\n",
        ]
    parts += [
        "## Phrase matches\n",
        fenced(report["banned_phrases"]),
        "## Skipped computed content\n",
        fenced(report["omitted_computed_jsx"]),
        "Skipped content was not reviewed. Check it separately.\n",
    ]
    return "\n".join(parts)


def export_report(client: Readlint, evaluation_id: str, output: Path) -> None:
    if os.name != "posix":
        raise ValueError(
            "Use a POSIX local filesystem for this permission-setting example."
        )
    if output.exists() or output.is_symlink():
        raise FileExistsError(
            "Choose a new output directory; existing paths are never reused."
        )
    evaluation = client.get_evaluation(str(UUID(evaluation_id)))
    if evaluation["status"] == "running":
        raise NotComplete(
            "The evaluation is running. Read the same ID later; no files were written."
        )
    if evaluation["status"] == "failed":
        raise NotComplete(
            "The evaluation failed. Inspect its status; no files were written."
        )
    markdown = editorial_record(evaluation)
    raw = json.dumps(evaluation, ensure_ascii=False, indent=2) + "\n"
    # mkdir is exclusive. The caller's umask can only make these modes stricter.
    output.mkdir(mode=0o700)
    for name, content in (("report.json", raw), ("editorial.md", markdown)):
        fd = os.open(output / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(content)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evaluation_id", type=UUID)
    parser.add_argument(
        "output", type=Path, help="New directory on a private local disk"
    )
    args = parser.parse_args()
    try:
        with Readlint(base_url="https://api.readlint.com") as client:
            export_report(client, str(args.evaluation_id), args.output)
    except ReadlintError as error:
        print(
            f"Read failed: {error.code}. No new evaluation was submitted.",
            file=sys.stderr,
        )
        return 1
    except NotComplete as error:
        print(str(error), file=sys.stderr)
        return 3
    except (OSError, ValueError, KeyError, TypeError):
        print(
            "Export failed. Check the ID, response shape and private output path. A partial local export may remain; use a new directory for retry.",
            file=sys.stderr,
        )
        return 1
    print("Saved report.json and editorial.md. Keep both files private.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
