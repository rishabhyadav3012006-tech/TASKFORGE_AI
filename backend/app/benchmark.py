"""CLI runner for Phase 11 Multi-Repository Demonstration & Benchmarking."""

from __future__ import annotations

from pathlib import Path

from app.services.benchmark import BenchmarkRunner


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    examples_dir = root / "examples"
    repos = [
        examples_dir / "ecommerce-app",
        examples_dir / "task-manager-app",
        examples_dir / "rest-api-service",
    ]
    report = BenchmarkRunner().run(repos, tasks_per_repo=3, validation_repeats=2)

    out_dir = root / "benchmarks"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "benchmark_report.md").write_text(report.markdown_report, encoding="utf-8")
    (out_dir / "benchmark_report.json").write_text(
        report.model_dump_json(indent=2), encoding="utf-8"
    )
    print(report.markdown_report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
