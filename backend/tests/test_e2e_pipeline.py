"""Phase 10 Comprehensive End-to-End Pipeline Tests (All 14 Scenarios + Failure Recovery)."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.database import Base, get_db
from app.main import app
from app.models.solutions import FileChange, ReferenceSolution, SolutionVerificationResult
from app.models.tasks import CodingTask
from app.models.tests import GeneratedTestSuite
from app.services.llm.client import LLMClient, LLMResponse
from app.services.task_generator import TaskGenerator


@pytest.fixture()
def e2e_client(tmp_path: Path) -> TestClient:
    """Isolated FastAPI TestClient with fresh SQLite database."""
    db_file = tmp_path / "e2e_taskforge.db"
    engine = create_engine(
        f"sqlite:///{db_file}", connect_args={"check_same_thread": False}
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def _build_ecommerce_zip_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(
            "ecommerce/requirements.txt",
            "fastapi>=0.115.0\npydantic>=2.9.0\nsqlalchemy>=2.0.0\n",
        )
        zf.writestr("ecommerce/backend/__init__.py", "")
        zf.writestr(
            "ecommerce/backend/discounts.py",
            '"""Discount calculation module."""\n\n\n'
            "def calculate_discount(total: float, percent: float) -> float:\n"
            '    """Calculate discounted order total."""\n'
            '    raise NotImplementedError("Coupon calculation pending")\n',
        )
        zf.writestr(
            "ecommerce/backend/orders.py",
            '"""Order routes."""\n\n'
            "from fastapi import FastAPI\n\n"
            "app = FastAPI()\n\n\n"
            '@app.post("/orders")\n'
            "def create_order(payload: dict):\n"
            '    return {"total": payload.get("total", 0)}\n',
        )
    buf.seek(0)
    return buf.read()


def test_e2e_14_scenarios_full_pipeline_and_reproducibility(
    e2e_client: TestClient,
) -> None:
    # 1. Upload a valid repository
    zip_bytes = _build_ecommerce_zip_bytes()
    upload_resp = e2e_client.post(
        "/api/repositories/upload",
        files={"file": ("ecommerce.zip", io.BytesIO(zip_bytes), "application/zip")},
    )
    assert upload_resp.status_code == 200
    upload_data = upload_resp.json()
    repo_id = upload_data["repository_id"]
    repo_root = upload_data["root_path"]

    # 2. Reject an invalid repository (non-ZIP, corrupt ZIP, missing path)
    assert (
        e2e_client.post(
            "/api/repositories/upload",
            files={"file": ("bad.txt", b"text", "text/plain")},
        ).status_code
        == 400
    )
    assert (
        e2e_client.post(
            "/api/repositories/upload",
            files={"file": ("corrupt.zip", b"not-a-zip", "application/zip")},
        ).status_code
        == 400
    )
    assert (
        e2e_client.post(
            "/api/repositories/analyze",
            json={"repo_path": "Z:/definitely/does/not/exist"},
        ).status_code
        == 400
    )

    # 3. Analyze a supported codebase (retrieve persisted report)
    report_resp = e2e_client.get(f"/api/repositories/{repo_id}/report")
    assert report_resp.status_code == 200
    report = report_resp.json()
    assert "FastAPI" in report["report"]["detected_frameworks"]
    assert report["report"]["api_surface_count"] >= 1

    # 4. Generate repository-relevant tasks
    gen_resp = e2e_client.post(
        "/api/tasks/generate",
        json={"repo_path": repo_root, "count": 2},
    )
    assert gen_resp.status_code == 200
    tasks = gen_resp.json()["tasks"]
    assert len(tasks) == 2

    # Pick the discount stub task for full validation
    discount_task = next(
        (t for t in tasks if "discounts.py" in t["expected_modified_files"][0]),
        tasks[0],
    )
    task_id = discount_task["task_id"]

    # 5. Verify generated requirements
    task_detail = e2e_client.get(f"/api/tasks/{task_id}").json()
    assert len(task_detail["functional_requirements"]) >= 2
    assert len(task_detail["technical_requirements"]) >= 2
    assert len(task_detail["acceptance_criteria"]) >= 2
    assert len(task_detail["edge_cases"]) >= 2
    assert len(task_detail["testing_requirements"]) >= 2

    # Failure recovery check: validating before solution/tests returns 400 cleanly
    premature_val = e2e_client.post(f"/api/tasks/{task_id}/validate")
    assert premature_val.status_code == 400

    # 6. Generate a reference implementation & 7. Verify compilation
    sol_resp = e2e_client.post(f"/api/tasks/{task_id}/reference-solution")
    assert sol_resp.status_code == 200
    sol_data = sol_resp.json()
    assert sol_data["accepted"] is True
    assert sol_data["verification"]["compiles"] is True
    assert sol_data["verification"]["imports_valid"] is True

    # 8. Generate automated tests
    tests_resp = e2e_client.post(f"/api/tasks/{task_id}/generate-tests")
    assert tests_resp.status_code == 200
    suite_data = tests_resp.json()
    assert suite_data["coverage_report"]["requirement_coverage_pct"] == 100.0

    # 9. Execute the test suite & 10. Verify expected pass result
    val1_resp = e2e_client.post(f"/api/tasks/{task_id}/validate")
    assert val1_resp.status_code == 200
    val1 = val1_resp.json()
    assert val1["status"] == "Passed"
    assert val1["workspace_destroyed"] is True

    # 10b. Negative test: wrong implementation fails tests as expected
    wrong_sol = ReferenceSolution(
        solution_id="sol_wrong",
        task_id=task_id,
        implementation_files=[
            FileChange(
                file_path="backend/discounts.py",
                action="modify",
                updated_content=(
                    "def calculate_discount(total: float, percent: float) -> float:\n"
                    "    return 99999.0\n"
                ),
            )
        ],
        modified_files=["backend/discounts.py"],
        explanation="Deliberately wrong implementation",
        verification=SolutionVerificationResult(compiles=True),
        accepted=False,
    )
    neg_val = e2e_client.post(
        "/api/tasks/validate",
        json={
            "repo_path": repo_root,
            "task": CodingTask(**task_detail).model_dump(mode="json"),
            "reference_solution": wrong_sol.model_dump(mode="json"),
            "test_suite": GeneratedTestSuite(**suite_data).model_dump(mode="json"),
        },
    )
    assert neg_val.status_code == 200
    assert neg_val.json()["status"] in {"Failed", "Partially Passed"}

    # 11. Detect duplicate tasks
    dup_eval = e2e_client.post(
        "/api/analytics/evaluate",
        json={"repository_name": "ecommerce", "tasks": [task_detail, task_detail]},
    )
    assert dup_eval.status_code == 200
    assert dup_eval.json()["diversity"]["duplicate_count"] == 1

    # 13. Repeat the same validation process
    val2_resp = e2e_client.post(f"/api/tasks/{task_id}/validate")
    assert val2_resp.status_code == 200
    val2 = val2_resp.json()

    # 12. Generate quality metrics & 14. Verify reproducible results
    assert val1["status"] == val2["status"] == "Passed"
    assert val1["test_summary"]["passed"] == val2["test_summary"]["passed"]
    assert val1["test_summary"]["failed"] == val2["test_summary"]["failed"] == 0

    diversity_resp = e2e_client.get("/api/analytics/diversity")
    assert diversity_resp.status_code == 200
    div_data = diversity_resp.json()
    assert div_data["reliability"]["has_execution_evidence"] is True
    assert div_data["reliability"]["repeated_execution_match_pct"] == 100.0

    overview_resp = e2e_client.get("/api/analytics/overview")
    assert overview_resp.status_code == 200
    assert overview_resp.json()["validated_tasks"] >= 1


def test_e2e_llm_failure_recovery_falls_back_cleanly(tmp_path: Path) -> None:
    """If an external LLM fails or returns invalid JSON, TaskGenerator recovers cleanly."""
    repo = tmp_path / "recovery_repo"
    repo.mkdir()
    (repo / "service.py").write_text(
        "def compute(x: int) -> int:\n    raise NotImplementedError('pending')\n",
        encoding="utf-8",
    )

    class FailingLLMClient(LLMClient):
        def resolve_provider(self) -> str:
            return "openai"

        def generate_json(self, system_prompt: str, user_prompt: str, **kwargs) -> LLMResponse:
            return LLMResponse(
                content="not-json",
                parsed_json=None,
                provider="openai",
                model="gpt-4o-mini",
                used_fallback=True,
                error="Simulated upstream timeout",
            )

    res = TaskGenerator(llm_client=FailingLLMClient()).generate_from_path(repo, count=1)
    assert res.total_generated == 1
    assert res.tasks[0].generation_mode == "deterministic_local"
