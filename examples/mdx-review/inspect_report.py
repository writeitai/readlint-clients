"""Locate unchanged literal prose in MDX source without executing it."""

import argparse
import json
from pathlib import Path


def source_lines(source: str, text: str) -> str:
    """Only map an exact, unique occurrence; never guess after normalization."""
    if not text or source.count(text) != 1:
        return "locate manually (text changed, normalized or repeated)"
    start = source.index(text)
    first = source.count("\n", 0, start) + 1
    last = first + text.count("\n")
    return f"lines {first}-{last}"


def inspect(source: str, evaluation: dict) -> str:
    if evaluation.get("status") != "complete" or not evaluation.get("report"):
        raise ValueError("A complete evaluation with a report is required.")
    report = evaluation["report"]
    output = [
        "Article checks:",
        json.dumps(report["article_checks"]),
        "",
        "Prose blocks (report indices, not line numbers):",
    ]
    for block in report["prose_blocks"]:
        output.extend(
            [
                (
                    f"Block {block['index']} | {block['kind']} | {block['section']}"
                    f" | {source_lines(source, block['text'])}"
                ),
                block["text"],
                f"Findings: {json.dumps(block['findings'])}",
                f"Unsure: {json.dumps(block['unsure'])}",
                "",
            ]
        )
    output.append("Omitted computed JSX (inspect rendered text manually):")
    output.extend(report["omitted_computed_jsx"] or ["(none listed)"])
    output.append("This list does not establish full rendered-page coverage.")
    return "\n".join(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("evaluation", type=Path)
    args = parser.parse_args()
    try:
        output = inspect(
            args.source.read_text(encoding="utf-8"),
            json.loads(args.evaluation.read_text(encoding="utf-8")),
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        parser.exit(
            1, "Use unchanged UTF-8 source and a complete CLI JSON evaluation.\n"
        )
    print(output)


if __name__ == "__main__":
    main()
