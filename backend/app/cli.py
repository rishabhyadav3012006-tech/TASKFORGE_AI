"""CLI entry point for Phase 1 Repository Inspection & Project Architecture."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app.services.analyzer import RepositoryAnalyzer
from app.services.opportunity_detector import OpportunityDetector


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="taskforge-analyze",
        description="Inspect a repository and generate architecture / opportunity reports.",
    )
    parser.add_argument("repo_path", type=Path, help="Path to the repository to analyze")
    parser.add_argument(
        "--format",
        choices=("json", "markdown"),
        default="markdown",
        help="Output format (default: markdown)",
    )
    parser.add_argument(
        "--opportunities",
        action="store_true",
        help="Run Phase 2 coding opportunity detection and output JSON",
    )
    args = parser.parse_args(argv)

    try:
        if args.opportunities:
            opp_report = OpportunityDetector().detect_from_path(args.repo_path)
            print(opp_report.model_dump_json(indent=2))
            return 0

        analyzer = RepositoryAnalyzer()
        result = analyzer.analyze(args.repo_path)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.format == "json":
        print(result.model_dump_json(indent=2))
    else:
        print(result.report.markdown_report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
