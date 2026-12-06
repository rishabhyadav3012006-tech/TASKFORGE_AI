"""Comprehensive tests for Phase 6 Isolated Execution & Validation Engine."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.models.solutions import FileChange, ReferenceSolution, SolutionVerificationResult
from app.models.tasks import CodingTask, InputOutputSpec
from app.models.tests import GeneratedTestFile, GeneratedTestSuite, TestCoverageReport
from app.services.execution import IsolatedExecutionEngine
from app.services.solution_generator import ReferenceSolutionGenerator
from app.services.test_generator import AutomatedTestGenerator


def _create_repo(root: Path) -> Path:
    backend = root / "backend"
    backend.mkdir(parents=True)
    (backend / "__init__.py").write_text("", encoding="utf-8")
    (backend / "pricing.py").write_text(
        '"""Pricing module."""\n\n\n'
        "def calculate_discount(total: float, percent: float) -> float:\n"
        '    """Calculate discounted price."""\n'
        '    raise NotImplementedError("Pending")\n',
        encoding="utf-8",
    )
    return root


def _discount_task() -> CodingTask:
    return CodingTask(
        task_id="task_exec_06",
        title="Implement calculate_discount",
        problem_statement="Implement percentage discount calculation with validation.",
        background_context="pricing.py currently raises NotImplementedError.",
        functional_requirements=["Calculate percentage discount", "Validate inputs"],
        technical_requirements=["Implement calculate_discount", "Raise ValueError on invalid inputs"],
        acceptance_criteria=["Valid inputs return discounted total", "Invalid inputs raise ValueError"],
        input_output_specs=[
            InputOutputSpec(
                input_description="total and percent",
                output_description="discounted total",
                example_input="calculate_discount(100.0, 20.0)",
                example_output="80.0",
            )
        ],
        edge_cases=["Zero total", "Negative total"],
        constraints=["Keep function signature"],
        expected_modified_files=["backend/pricing.py"],
        category="backend_development",
        difficulty="medium",
        estimated_completion_minutes=45,
        testing_requirements=["Valid test", "Boundary tests"],
    )


def test_isolated_execution_passes_valid_solution_and_destroys_workspace(tmp_path: Path) -> None:
    repo = _create_repo(tmp_path)
    orig_bytes = (repo / "backend" / "pricing.py").read_bytes()
    task = _discount_task()

    ref_sol = ReferenceSolutionGenerator().generate(repo, task)
    suite = AutomatedTestGenerator().generate(repo, task, reference_solution=ref_sol)
    result = IsolatedExecutionEngine().validate(repo, task, ref_sol, suite)

    assert (repo / "backend" / "pricing.py").read_bytes() == orig_bytes
    assert result.workspace_destroyed is True
    assert result.static_analysis_passed is True
    assert result.build_passed is True
    assert result.tests_passed is True
    assert result.status == "Passed"
    assert result.test_summary.passed >= 4
    assert result.test_summary.failed == 0
    assert result.test_summary.pass_rate_pct == 100.0
    assert len(result.step_logs) == 3  # static_analysis, build_compile, execute_tests


def test_isolated_execution_detects_partially_passed_and_failed(tmp_path: Path) -> None:
    repo = _create_repo(tmp_path)
    task = _discount_task()
    ref_sol = ReferenceSolutionGenerator().generate(repo, task)

    partial_suite = GeneratedTestSuite(
        suite_id="suite_partial",
        task_id=task.task_id,
        test_files=[
            GeneratedTestFile(
                file_path="tests/test_partial.py",
                framework="pytest",
                test_type="unit",
                content=(
                    "from backend import pricing\n\n"
                    "def test_pass():\n"
                    "    assert pricing.calculate_discount(100.0, 10.0) == 90.0\n\n"
                    "def test_fail():\n"
                    "    assert pricing.calculate_discount(100.0, 10.0) == 999.0\n"
                ),
                test_count=2,
            )
        ],
        coverage_report=TestCoverageReport(
            total_requirements=1, covered_requirements=1, requirement_coverage_pct=100.0
        ),
    )
    partial_res = IsolatedExecutionEngine().validate(repo, task, ref_sol, partial_suite)
    assert partial_res.status == "Partially Passed"
    assert partial_res.test_summary.passed == 1
    assert partial_res.test_summary.failed == 1
    assert partial_res.workspace_destroyed is True


def test_isolated_execution_detects_execution_error_on_broken_build(tmp_path: Path) -> None:
    repo = _create_repo(tmp_path)
    task = _discount_task()
    broken_sol = ReferenceSolution(
        solution_id="sol_broken",
        task_id=task.task_id,
        implementation_files=[
            FileChange(
                file_path="backend/pricing.py",
                action="modify",
                updated_content="def broken(:\n    pass\n",
            )
        ],
        modified_files=["backend/pricing.py"],
        explanation="Broken syntax",
        verification=SolutionVerificationResult(),
        accepted=False,
    )
    suite = AutomatedTestGenerator().generate(repo, task)
    res = IsolatedExecutionEngine().validate(repo, task, broken_sol, suite)
    assert res.status == "Execution Error"
    assert res.build_passed is False
    assert res.workspace_destroyed is True


def test_api_validate_task_endpoint(tmp_path: Path) -> None:
    repo = _create_repo(tmp_path)
    task = _discount_task()
    ref_sol = ReferenceSolutionGenerator().generate(repo, task)
    suite = AutomatedTestGenerator().generate(repo, task, reference_solution=ref_sol)

    client = TestClient(app)
    resp = client.post(
        "/api/tasks/validate",
        json={
            "repo_path": str(repo),
            "task": task.model_dump(mode="json"),
            "reference_solution": ref_sol.model_dump(mode="json"),
            "test_suite": suite.model_dump(mode="json"),
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "Passed"
    assert body["workspace_destroyed"] is True
