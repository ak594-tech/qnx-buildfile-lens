"""Command-line interface for QNX Buildfile Lens."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .linter import Finding, Review, lint_file


def _sarif(review: Review) -> dict[str, object]:
    rules: dict[str, dict[str, object]] = {}
    results: list[dict[str, object]] = []
    for finding in review.findings:
        rules.setdefault(
            finding.rule_id,
            {
                "id": finding.rule_id,
                "helpUri": finding.help_uri,
                "shortDescription": {"text": finding.rule_id.replace("-", " ").lower()},
            },
        )
        level = {"error": "error", "warning": "warning", "info": "note"}[finding.severity]
        results.append(
            {
                "ruleId": finding.rule_id,
                "level": level,
                "message": {"text": finding.message},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": review.source},
                            "region": {"startLine": finding.line, "startColumn": finding.column},
                        }
                    }
                ],
            }
        )
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "QNX Buildfile Lens",
                        "informationUri": "https://www.qnx.com/developers/docs/8.0/",
                        "rules": list(rules.values()),
                    }
                },
                "results": results,
            }
        ],
    }


def _human(review: Review) -> str:
    lines = ["QNX Buildfile Lens — documentation-based static review", f"Input: {review.source}"]
    if review.architecture:
        lines.append(
            "Declared target: "
            f"{review.architecture['processor']} / {review.architecture['ifs_layout']} (from virtual attribute)"
        )
    else:
        lines.append("Declared target: not determined from a virtual attribute")
    lines.append(
        f"Findings: {review.error_count} error(s), {review.warning_count} warning(s), {review.info_count} info"
    )
    if not review.findings:
        lines.append("No findings from the limited checks implemented.")
    for item in review.findings:
        lines.append(
            f"{item.severity.upper():7} {item.rule_id} {item.line}:{item.column} — {item.message}"
        )
        lines.append(f"         Reference: {item.help_uri}")
    lines.append("No QNX tool was run; this report does not prove mkifs success or target bootability.")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qnx-buildfile-lens",
        description="Conservative static review of documented QNX SDP 8.0 OS image buildfile constructs.",
        epilog="This tool does not run QNX software, mkifs, qcc, or target images.",
    )
    parser.add_argument("buildfile", type=Path, help="UTF-8 QNX OS image buildfile text")
    parser.add_argument(
        "--format", choices=("human", "json", "sarif"), default="human",
        help="report format (default: human)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        review = lint_file(args.buildfile)
    except FileNotFoundError:
        print(f"error: file not found: {args.buildfile}", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print("error: input is not valid UTF-8 text; no bytes were changed", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: cannot read input: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        print(json.dumps(review.to_dict(), indent=2, ensure_ascii=False))
    elif args.format == "sarif":
        print(json.dumps(_sarif(review), indent=2, ensure_ascii=False))
    else:
        print(_human(review))
    return 1 if review.error_count else 0


if __name__ == "__main__":
    raise SystemExit(main())
