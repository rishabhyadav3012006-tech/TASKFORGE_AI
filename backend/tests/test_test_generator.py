"""Comprehensive tests for Phase 5 Automated Test Generation."""

from __future__ import annotations

import ast
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.models.tasks import CodingTask, InputOutputSpec
from app.services.solution_generator import ReferenceSolutionGenerator
from app.services.test_generator import AutomatedTestGenerator


def _create_fullstack_repo(root: Path) -> Path:
    backend = root / "backend"
    backend.mkdir(parents=True)
    (backend / "pricing.py").write_text(
        """
def calculate_discount(total: float, percent: float) -> float:
    raise NotImplementedError("Pending")
""".strip()
        + "\n",
        encoding="utf-8",
    )
    (backend / "routes.py").write_text(
        """
from fastapi import FastAPI

app = FastAPI()

@app.post("/orders")
def create_order(payload: dict):
    return {"total": payload.get("total", 0)}
""".strip()
        + "\n",
        encoding="utf-8",
    )
    frontend = root / "frontend"
    frontend.mkdir(parents=True)
    (frontend / "CouponBox.tsx").write_text(
        "export function CouponBox() { return null; }\n",
        encoding="utf-8",
    )
    return root


def _discount_task() -> CodingTask:
    return CodingTask(
        task_id="task_disc_05",
        title="Implement calculate_discount with boundary validation",
        problem_statement="Implement percentage discount calculation.",
        background_context="calculate_discount is currently unimplemented.",
        functional_requirements=[
            "Apply valid percentage discount to order total",
            "Reject negative totals and percentages outside 0-100",
        ],
        technical_requirements=[
            "Implement calculate_discount in backend/pricing.py",
            "Raise ValueError on invalid inputs",
        ],
        acceptance_criteria=[
            "Valid discount returns expected float",
            "Invalid inputs raise ValueError",
        ],
        input_output_specs=[
            InputOutputSpec(
                input_description="total and percent floats",
                output_description="discounted float total",
                example_input="calculate_discount(100.0, 20.0)",
                example_output="80.0",
            )
        ],
        edge_cases=["Zero total", "100% discount", "Negative total"],
        constraints=["Preserve signature"],
        expected_modified_files=["backend/pricing.py"],
        category="backend_development",
        difficulty="medium",
        estimated_completion_minutes=45,
        testing_requirements=["Valid discount test", "Boundary and error tests"],
    )


def test_automated_test_generator_unit_tests_and_traceability(tmp_path: Path) -> None:
    repo = _create_fullstack_repo(tmp_path)
    task = _discount_task()
    ref_sol = ReferenceSolutionGenerator().generate(repo, task)

    suite = AutomatedTestGenerator().generate(repo, task, reference_solution=ref_sol)

    assert len(suite.test_files) == 1
    tf = suite.test_files[0]
    assert tf.framework == "pytest"
    assert tf.test_type == "unit"
    assert tf.test_count >= 4
    ast.parse(tf.content)  # Must be valid Python syntax

    assert suite.coverage_report.requirement_coverage_pct == 100.0
    assert suite.coverage_report.uncovered_requirements == []
    assert "happy_path" in suite.coverage_report.scenario_counts
    assert "boundary" in suite.coverage_report.scenario_counts
    assert "invalid_input" in suite.coverage_report.scenario_counts
    assert "regression" in suite.coverage_report.scenario_counts


def test_automated_test_generator_api_and_frontend_e2e(tmp_path: Path) -> None:
    repo = _create_fullstack_repo(tmp_path)

    api_task = CodingTask(
        task_id="task_api_05",
        title="Validate POST /orders payload",
        problem_statement="Add schema validation to POST /orders.",
        background_context="backend/routes.py accepts raw dict.",
        functional_requirements=["Validate order total", "Reject negative total"],
        technical_requirements=["Use Pydantic BaseModel", "Return 422 on invalid input"],
        acceptance_criteria=["Valid order returns 200", "Invalid order rejected"],
        input_output_specs=[
            InputOutputSpec(
                input_description="Order JSON",
                output_description="Order response JSON",
                example_input='{"total": 50.0}',
                example_output='{"total": 50.0}',
            )
        ],
        edge_cases=["Negative total", "Missing total"],
        constraints=["Keep /orders route"],
        expected_modified_files=["backend/routes.py"],
        category="api_development",
        difficulty="medium",
        estimated_completion_minutes=45,
        testing_requirements=["Valid API test", "Invalid payload API test"],
    )
    api_suite = AutomatedTestGenerator().generate(repo, api_task)
    assert api_suite.test_files[0].test_type == "api"
    assert "TestClient" in api_suite.test_files[0].content

    fe_task = CodingTask(
        task_id="task_fe_05",
        title="Add error message display to CouponBox",
        problem_statement="Render validation error in CouponBox.tsx.",
        background_context="CouponBox.tsx has TODO for error display.",
        functional_requirements=["Display invalid coupon error", "Clear error on valid input"],
        technical_requirements=["Update CouponBox.tsx", "Add component tests"],
        acceptance_criteria=["Error text visible", "No crash on empty input"],
        input_output_specs=[
            InputOutputSpec(
                input_description="Coupon code string",
                output_description="Rendered feedback element",
                example_input="INVALID",
                example_output="Error banner shown",
            )
        ],
        edge_cases=["Empty string", "Whitespace only"],
        constraints=["Keep existing props"],
        expected_modified_files=["frontend/CouponBox.tsx"],
        category="frontend_development",
        difficulty="easy",
        estimated_completion_minutes=30,
        testing_requirements=["Component render test", "E2E flow test"],
    )
    fe_suite = AutomatedTestGenerator().generate(repo, fe_task)
    types = {tf.test_type for tf in fe_suite.test_files}
    assert {"frontend_component", "e2e"}.issubset(types)


def test_api_generate_tests_endpoint(tmp_path: Path) -> None:
    repo = _create_fullstack_repo(tmp_path)
    task = _discount_task()
    client = TestClient(app)

    resp = client.post(
        "/api/tasks/generate-tests",
        json={"repo_path": str(repo), "task": task.model_dump(mode="json")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["task_id"] == task.task_id
    assert body["coverage_report"]["requirement_coverage_pct"] == 100.0
