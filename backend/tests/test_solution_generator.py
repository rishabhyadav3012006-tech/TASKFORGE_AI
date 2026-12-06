"""Comprehensive tests for Phase 4 Reference Solution Generator."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.models.solutions import FileChange
from app.models.tasks import CodingTask, InputOutputSpec
from app.services.llm.client import LLMClient, LLMResponse
from app.services.solution_generator import ReferenceSolutionGenerator, SolutionVerifier


def _create_repo(root: Path) -> Path:
    backend = root / "backend"
    backend.mkdir(parents=True)
    (backend / "pricing.py").write_text(
        """
def existing_helper(x: int) -> int:
    return x * 2

def calculate_discount(total: float, percent: float) -> float:
    raise NotImplementedError("Discount not implemented")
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
    try:
        return {"total": payload.get("total", 0)}
    except Exception:
        pass
""".strip()
        + "\n",
        encoding="utf-8",
    )
    return root


def _make_discount_task() -> CodingTask:
    return CodingTask(
        task_id="task_discount_01",
        title="Implement calculate_discount in backend/pricing.py",
        problem_statement="Implement percentage discount calculation with boundary validation.",
        background_context="calculate_discount currently raises NotImplementedError.",
        functional_requirements=[
            "Apply percentage discount to order total",
            "Reject negative totals and invalid percentages",
        ],
        technical_requirements=[
            "Implement calculate_discount in backend/pricing.py",
            "Preserve existing_helper function",
        ],
        acceptance_criteria=[
            "Valid inputs return discounted total",
            "Invalid inputs raise ValueError",
        ],
        input_output_specs=[
            InputOutputSpec(
                input_description="total=100.0, percent=20.0",
                output_description="80.0 discounted total",
                example_input="calculate_discount(100.0, 20.0)",
                example_output="80.0",
            )
        ],
        edge_cases=["Negative total", "Percent > 100"],
        constraints=["Do not break existing_helper"],
        expected_modified_files=["backend/pricing.py"],
        category="backend_development",
        difficulty="medium",
        estimated_completion_minutes=45,
        testing_requirements=["Valid discount test", "Boundary tests"],
    )


def test_reference_solution_implements_stub_compiles_and_preserves_repo(tmp_path: Path) -> None:
    repo = _create_repo(tmp_path)
    orig_bytes = (repo / "backend" / "pricing.py").read_bytes()
    task = _make_discount_task()

    sol = ReferenceSolutionGenerator().generate(repo, task)

    # Original repository must remain untouched
    assert (repo / "backend" / "pricing.py").read_bytes() == orig_bytes

    assert sol.accepted is True
    assert sol.verification.compiles is True
    assert sol.verification.imports_valid is True
    assert sol.verification.scope_valid is True
    assert sol.verification.preserves_existing_symbols is True
    assert sol.modified_files == ["backend/pricing.py"]

    # Execute the generated reference code to verify actual runtime behavior
    ns: dict = {}
    exec(sol.implementation_files[0].updated_content, ns)  # noqa: S102
    assert ns["existing_helper"](5) == 10
    assert ns["calculate_discount"](100.0, 20.0) == 80.0
    assert ns["calculate_discount"](0.0, 50.0) == 0.0


def test_reference_solution_fixes_validation_and_error_handling(tmp_path: Path) -> None:
    repo = _create_repo(tmp_path)
    task = CodingTask(
        task_id="task_routes_01",
        title="Add Pydantic validation and error propagation to /orders",
        problem_statement="Validate payload in create_order and remove silent except pass.",
        background_context="backend/routes.py accepts raw dict and swallows exceptions.",
        functional_requirements=["Validate order payload", "Propagate errors explicitly"],
        technical_requirements=["Use Pydantic BaseModel", "Raise explicit exception"],
        acceptance_criteria=["Invalid payload rejected", "Errors not swallowed"],
        input_output_specs=[
            InputOutputSpec(
                input_description="JSON order payload",
                output_description="Validated order dict",
                example_input='{"total": 50.0}',
                example_output='{"total": 50.0}',
            )
        ],
        edge_cases=["Negative total", "Missing total"],
        constraints=["Keep /orders route path"],
        expected_modified_files=["backend/routes.py"],
        category="security_improvements",
        difficulty="medium",
        estimated_completion_minutes=45,
        testing_requirements=["Valid payload test", "Invalid payload test"],
    )

    sol = ReferenceSolutionGenerator().generate(repo, task)
    assert sol.accepted is True
    updated = sol.implementation_files[0].updated_content
    assert "BaseModel" in updated
    assert "except Exception as exc:" in updated


def test_solution_verifier_rejects_broken_or_out_of_scope_solutions(tmp_path: Path) -> None:
    repo = _create_repo(tmp_path)
    task = _make_discount_task()
    verifier = SolutionVerifier()

    bad_changes = [
        FileChange(
            file_path="backend/pricing.py",
            action="modify",
            original_content=(repo / "backend" / "pricing.py").read_text(encoding="utf-8"),
            updated_content="def broken(:\n    pass\n",  # Syntax error + deleted existing_helper
        ),
        FileChange(
            file_path="backend/routes.py",  # Out of scope
            action="modify",
            updated_content="x = 1\n",
        ),
    ]

    result = verifier.verify(repo, task, bad_changes)
    assert result.compiles is False
    assert result.scope_valid is False
    assert result.preserves_existing_symbols is False
    assert len(result.errors) >= 3


def test_reference_solution_rejects_bad_llm_output_via_verifier(tmp_path: Path) -> None:
    repo = _create_repo(tmp_path)
    task = _make_discount_task()

    class BrokenLLMClient(LLMClient):
        def resolve_provider(self) -> str:
            return "openai"

        def generate_json(self, system_prompt: str, user_prompt: str, **kwargs) -> LLMResponse:
            return LLMResponse(
                content="{}",
                parsed_json={
                    "implementation_files": [
                        {
                            "file_path": "backend/pricing.py",
                            "action": "modify",
                            "updated_content": "def calculate_discount(total, percent):\n    return 0\n",
                            "diff_summary": "Accidentally deleted existing_helper",
                        }
                    ],
                    "explanation": "Implemented discount",
                    "dependency_changes": [],
                },
                provider="openai",
                model="gpt-4o-mini",
                used_fallback=False,
            )

    sol = ReferenceSolutionGenerator(llm_client=BrokenLLMClient()).generate(repo, task)
    assert sol.accepted is False
    assert sol.verification.preserves_existing_symbols is False


def test_api_reference_solution_endpoint(tmp_path: Path) -> None:
    repo = _create_repo(tmp_path)
    task = _make_discount_task()
    client = TestClient(app)

    resp = client.post(
        "/api/tasks/reference-solution",
        json={"repo_path": str(repo), "task": task.model_dump(mode="json")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["accepted"] is True
    assert body["task_id"] == task.task_id
