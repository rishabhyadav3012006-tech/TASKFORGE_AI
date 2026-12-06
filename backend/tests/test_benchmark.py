"""Tests for Phase 11 Multi-Repository Demonstration & Benchmarking."""

from __future__ import annotations

from pathlib import Path

from app.services.benchmark import BenchmarkRunner


def test_benchmark_runner_across_three_repository_types() -> None:
    root = Path(__file__).resolve().parents[2]
    repos = [
        root / "examples" / "ecommerce-app",
        root / "examples" / "task-manager-app",
        root / "examples" / "rest-api-service",
    ]
    report = BenchmarkRunner().run(repos, tasks_per_repo=2, validation_repeats=2)

    assert len(report.repositories) == 3
    assert report.total_tasks_generated == 6
    assert report.overall_solution_acceptance_pct == 100.0
    assert report.overall_reproducibility_pct == 100.0
    for r in report.repositories:
        assert r.duplicate_count == 0
        assert r.validation_runs_total == 4
        assert r.validation_runs_passed == 4
