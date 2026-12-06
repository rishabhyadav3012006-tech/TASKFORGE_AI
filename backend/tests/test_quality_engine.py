"""Comprehensive tests for Phase 7 Task Quality & Diversity Engine."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.models.solutions import ReferenceSolution, SolutionVerificationResult
from app.models.tasks import CodingTask, DifficultyLevel, InputOutputSpec, TaskCategory
from app.models.tests import GeneratedTestSuite, TestCoverageReport
from app.models.validation import TestRunSummary, ValidationResult
from app.services.quality import QualityDiversityEngine


def _make_task(
    task_id: str,
    title: str,
    problem: str,
    file_path: str,
    category: TaskCategory,
    difficulty: DifficultyLevel,
    reqs: list[str],
) -> CodingTask:
    return CodingTask(
        task_id=task_id,
        title=title,
        problem_statement=problem,
        background_context=f"Context for {title} in {file_path}.",
        functional_requirements=reqs,
        technical_requirements=["Follow existing repo conventions", f"Modify {file_path}"],
        acceptance_criteria=[
            "Return expected output on valid inputs",
            "Reject invalid inputs with appropriate error status",
        ],
        input_output_specs=[
            InputOutputSpec(
                input_description="Valid domain input",
                output_description="Expected structured output",
                example_input="input_a",
                example_output="output_a",
            )
        ],
        edge_cases=["Empty input", "Boundary value"],
        constraints=["Preserve public API"],
        expected_modified_files=[file_path],
        category=category,
        difficulty=difficulty,
        estimated_completion_minutes=60,
        testing_requirements=["Unit tests", "Negative tests"],
    )


def test_quality_engine_scores_diverse_tasks_and_requires_execution_evidence() -> None:
    tasks = [
        _make_task(
            "task_1",
            "Implement discount coupon validation",
            "Validate promotional discount codes and expiration dates at checkout.",
            "backend/pricing.py",
            "feature_development",
            "easy",
            ["Reject expired coupon codes", "Calculate percentage discount"],
        ),
        _make_task(
            "task_2",
            "Add pagination to SQLAlchemy order queries",
            "Prevent unbounded database table scans by adding limit and offset parameters.",
            "backend/orders.py",
            "performance_optimization",
            "medium",
            ["Support limit and offset query params", "Return total count metadata"],
        ),
        _make_task(
            "task_3",
            "Build accessible checkout error banner component",
            "Render validation errors and ARIA alerts in the frontend checkout form.",
            "frontend/CheckoutError.tsx",
            "frontend_development",
            "hard",
            ["Display API validation errors inline", "Clear error banner on resubmit"],
        ),
    ]

    report_no_exec = QualityDiversityEngine().evaluate(
        repository_name="shop-app",
        tasks=tasks,
    )

    assert report_no_exec.diversity.duplicate_count == 0
    assert report_no_exec.diversity.diversity_score > 60.0
    assert report_no_exec.diversity.difficulty_spread_score == 1.0
    # Must NOT claim reliability without execution evidence
    assert report_no_exec.reliability.has_execution_evidence is False
    assert report_no_exec.reliability.reliability_score == 0.0


def test_quality_engine_detects_duplicate_tasks() -> None:
    t1 = _make_task(
        "task_dup_1",
        "Implement discount coupon validation",
        "Validate promotional discount codes and expiration dates during checkout.",
        "backend/pricing.py",
        "feature_development",
        "medium",
        ["Validate coupon code", "Reject expired coupon codes"],
    )
    t2 = _make_task(
        "task_dup_2",
        "Implement discount coupon validation",
        "Validate promotional discount codes and expiration dates during checkout.",
        "backend/pricing.py",
        "feature_development",
        "medium",
        ["Validate coupon code", "Reject expired coupon codes"],
    )

    report = QualityDiversityEngine().evaluate(repository_name="shop-app", tasks=[t1, t2])
    assert report.diversity.duplicate_count == 1
    assert report.diversity.duplicate_pairs[0].is_duplicate is True
    assert report.diversity.duplicate_pairs[0].similarity_score >= 0.75


def test_quality_engine_computes_reliability_from_repeated_executions() -> None:
    task = _make_task(
        "task_rel_1",
        "Implement calculate_discount",
        "Implement percentage discount calculation with boundary validation.",
        "backend/pricing.py",
        "backend_development",
        "medium",
        ["Apply discount percentage", "Reject negative totals"],
    )
    sol = ReferenceSolution(
        solution_id="sol_1",
        task_id=task.task_id,
        explanation="Implemented",
        verification=SolutionVerificationResult(
            compiles=True, imports_valid=True, scope_valid=True, preserves_existing_symbols=True
        ),
        accepted=True,
    )
    suite = GeneratedTestSuite(
        suite_id="suite_1",
        task_id=task.task_id,
        coverage_report=TestCoverageReport(
            total_requirements=6, covered_requirements=6, requirement_coverage_pct=100.0
        ),
    )
    val1 = ValidationResult(
        execution_id="exec_1",
        task_id=task.task_id,
        status="Passed",
        static_analysis_passed=True,
        build_passed=True,
        tests_passed=True,
        test_summary=TestRunSummary(total_tests=4, passed=4, failed=0, pass_rate_pct=100.0),
    )
    val2 = ValidationResult(
        execution_id="exec_2",
        task_id=task.task_id,
        status="Passed",
        static_analysis_passed=True,
        build_passed=True,
        tests_passed=True,
        test_summary=TestRunSummary(total_tests=4, passed=4, failed=0, pass_rate_pct=100.0),
    )

    report = QualityDiversityEngine().evaluate(
        repository_name="shop-app",
        tasks=[task],
        solutions=[sol],
        test_suites=[suite],
        validations=[val1, val2],
    )
    assert report.reliability.has_execution_evidence is True
    assert report.reliability.reference_pass_rate_pct == 100.0
    assert report.reliability.repeated_execution_match_pct == 100.0
    assert report.reliability.reliability_score == 100.0
    assert report.task_qualities[0].reproducibility_score == 100.0
    assert report.task_qualities[0].reference_solution_validity == 100.0


def test_api_evaluate_endpoint() -> None:
    task = _make_task(
        "task_api_q",
        "Add input validation",
        "Validate request payloads in checkout API.",
        "backend/api.py",
        "security_improvements",
        "easy",
        ["Validate payload schema", "Return 422 on invalid data"],
    )
    client = TestClient(app)
    resp = client.post(
        "/api/analytics/evaluate",
        json={"repository_name": "shop-app", "tasks": [task.model_dump(mode="json")]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_tasks"] == 1
    assert body["reliability"]["has_execution_evidence"] is False
