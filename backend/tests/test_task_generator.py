"""Comprehensive tests for Phase 3 AI Coding Task Generator."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.models.tasks import CodingTask, InputOutputSpec
from app.services.analyzer import RepositoryAnalyzer
from app.services.llm.client import LLMClient, LLMResponse
from app.services.task_generator import TaskGenerator, TaskValidator


def _create_sample_repo(root: Path) -> Path:
    backend = root / "backend"
    backend.mkdir(parents=True)
    (backend / "requirements.txt").write_text("fastapi\npydantic\nsqlalchemy\n", encoding="utf-8")
    (backend / "models.py").write_text(
        """
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    pass

class Coupon(Base):
    __tablename__ = "coupons"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str]
""".strip(),
        encoding="utf-8",
    )
    (backend / "checkout.py").write_text(
        """
from fastapi import FastAPI

app = FastAPI()

@app.post("/checkout")
def checkout(payload: dict):
    # TODO: apply coupon discount
    return {"total": payload.get("total", 0)}

def calculate_discount(total: float, percent: float) -> float:
    raise NotImplementedError("Pending")
""".strip(),
        encoding="utf-8",
    )
    frontend = root / "frontend" / "components"
    frontend.mkdir(parents=True)
    (frontend / "CouponBox.tsx").write_text(
        "// TODO: show validation error message\nexport function CouponBox() { return null; }\n",
        encoding="utf-8",
    )
    return root


def test_task_generator_produces_all_14_fields_across_difficulties(tmp_path: Path) -> None:
    repo = _create_sample_repo(tmp_path)
    generator = TaskGenerator()
    result = generator.generate_from_path(
        repo,
        count=4,
        difficulties=["easy", "medium", "hard"],
    )

    assert result.total_generated == 4
    assert result.total_rejected == 0
    assert {t.difficulty for t in result.tasks} == {"easy", "medium", "hard"}

    for task in result.tasks:
        assert task.task_id.startswith("task_")
        assert len(task.title) >= 5
        assert len(task.problem_statement) >= 15
        assert len(task.background_context) >= 15
        assert len(task.functional_requirements) >= 2
        assert len(task.technical_requirements) >= 2
        assert len(task.acceptance_criteria) >= 2
        assert len(task.input_output_specs) >= 1
        assert len(task.edge_cases) >= 2
        assert len(task.constraints) >= 1
        assert len(task.expected_modified_files) >= 1
        assert task.estimated_completion_minutes >= 10
        assert len(task.testing_requirements) >= 2


def test_task_validator_rejects_incomplete_and_contradictory_tasks(tmp_path: Path) -> None:
    repo = _create_sample_repo(tmp_path)
    analysis = RepositoryAnalyzer().analyze(repo)
    validator = TaskValidator()

    contradictory_task = CodingTask(
        task_id="task_bad_001",
        title="Implement frontend coupon UI",
        problem_statement="Build a responsive coupon UI component for checkout.",
        background_context="Frontend checkout component needs coupon input.",
        functional_requirements=["Allow entering coupon code", "Display discount amount"],
        technical_requirements=["Use React state", "Validate input"],
        acceptance_criteria=["User sees discount", "Error shown for invalid code"],
        input_output_specs=[
            InputOutputSpec(
                input_description="Coupon code string",
                output_description="Updated UI state",
                example_input="SAVE20",
                example_output="20% applied",
            )
        ],
        edge_cases=["Empty code", "Expired code"],
        constraints=["Keep existing layout"],
        expected_modified_files=["backend/nonexistent_module.py"],
        category="frontend_development",
        difficulty="easy",
        estimated_completion_minutes=240,  # Contradicts 'easy'
        testing_requirements=["Render test", "Invalid code test"],
    )

    is_valid, reasons = validator.validate(
        contradictory_task, analysis, seen_titles={"implement frontend coupon ui"}
    )
    assert is_valid is False
    assert any("Duplicate task title" in r for r in reasons)
    assert any("Contradictory difficulty/time" in r for r in reasons)
    assert any("does not exist" in r for r in reasons)
    assert any("frontend_development" in r for r in reasons)


def test_task_generator_accepts_valid_llm_json_and_rejects_invalid_llm_task(
    tmp_path: Path,
) -> None:
    repo = _create_sample_repo(tmp_path)

    class StubLLMClient(LLMClient):
        def __init__(self) -> None:
            super().__init__()
            self.calls = 0

        def resolve_provider(self) -> str:
            return "openai"

        def generate_json(self, system_prompt: str, user_prompt: str, **kwargs) -> LLMResponse:
            self.calls += 1
            if self.calls == 1:
                return LLMResponse(
                    content="{}",
                    parsed_json={
                        "title": "Implement discount calculation in calculate_discount",
                        "problem_statement": "Implement percentage discount calculation with boundary checks.",
                        "background_context": "backend/checkout.py currently raises NotImplementedError.",
                        "functional_requirements": [
                            "Calculate percentage discount on order total",
                            "Reject negative totals or invalid percentages",
                            "Cap discount at order total",
                        ],
                        "technical_requirements": [
                            "Implement calculate_discount in backend/checkout.py",
                            "Raise ValueError on invalid inputs",
                        ],
                        "acceptance_criteria": [
                            "Valid percentage returns discounted total",
                            "Negative inputs raise ValueError",
                            "Unit tests pass",
                        ],
                        "input_output_specs": [
                            {
                                "input_description": "total=100.0, percent=20.0",
                                "output_description": "80.0 (discounted order total)",
                                "example_input": "calculate_discount(100.0, 20.0)",
                                "example_output": "80.0",
                            }
                        ],
                        "edge_cases": ["Zero total", "Negative percent", "Percent > 100"],
                        "constraints": ["Preserve function signature"],
                        "expected_modified_files": ["backend/checkout.py"],
                        "category": "backend_development",
                        "difficulty": "medium",
                        "estimated_completion_minutes": 45,
                        "testing_requirements": ["Valid discount test", "Boundary tests"],
                    },
                    provider="openai",
                    model="gpt-4o-mini",
                    used_fallback=False,
                )
            # Second call returns a contradictory task (hallucinated file)
            return LLMResponse(
                content="{}",
                parsed_json={
                    "title": "Hallucinated task",
                    "problem_statement": "Modify a non-existent file in the repository.",
                    "background_context": "Testing validator rejection of LLM hallucinations.",
                    "functional_requirements": ["Req 1", "Req 2"],
                    "technical_requirements": ["Tech 1", "Tech 2"],
                    "acceptance_criteria": ["AC 1", "AC 2"],
                    "input_output_specs": [
                        {
                            "input_description": "Input",
                            "output_description": "Output",
                            "example_input": "x=1",
                            "example_output": "y=2",
                        }
                    ],
                    "edge_cases": ["Edge 1", "Edge 2"],
                    "constraints": ["Constraint 1"],
                    "expected_modified_files": ["does/not/exist.py"],
                    "category": "backend_development",
                    "difficulty": "easy",
                    "estimated_completion_minutes": 30,
                    "testing_requirements": ["Test 1", "Test 2"],
                },
                provider="openai",
                model="gpt-4o-mini",
                used_fallback=False,
            )

    generator = TaskGenerator(llm_client=StubLLMClient())
    result = generator.generate_from_path(repo, count=2)
    assert result.total_generated == 1
    assert result.total_rejected == 1
    assert result.tasks[0].generation_mode == "llm"
    assert result.rejected_tasks[0].task_title == "Hallucinated task"


def test_api_generate_tasks_endpoint(tmp_path: Path) -> None:
    repo = _create_sample_repo(tmp_path)
    client = TestClient(app)

    resp = client.post(
        "/api/tasks/generate",
        json={"repo_path": str(repo), "count": 3, "difficulties": ["easy", "medium", "hard"]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_generated"] == 3
    assert len(body["tasks"]) == 3
