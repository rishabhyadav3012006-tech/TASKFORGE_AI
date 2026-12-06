"""Structured schemas for Phase 3 AI Coding Task Generator."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

TaskCategory = Literal[
    "feature_development",
    "bug_fixing",
    "api_development",
    "database_modifications",
    "frontend_development",
    "backend_development",
    "refactoring",
    "performance_optimization",
    "security_improvements",
]

DifficultyLevel = Literal["easy", "medium", "hard"]


class InputOutputSpec(BaseModel):
    """Input and output specification for a coding task."""

    input_description: str = Field(..., min_length=5)
    output_description: str = Field(..., min_length=5)
    example_input: str = Field(..., min_length=2)
    example_output: str = Field(..., min_length=2)


class CodingTask(BaseModel):
    """Complete, self-contained coding challenge with all 14 required fields."""

    task_id: str = Field(..., min_length=3)
    title: str = Field(..., min_length=5)
    problem_statement: str = Field(..., min_length=15)
    background_context: str = Field(..., min_length=15)
    functional_requirements: list[str] = Field(..., min_length=2)
    technical_requirements: list[str] = Field(..., min_length=2)
    acceptance_criteria: list[str] = Field(..., min_length=2)
    input_output_specs: list[InputOutputSpec] = Field(..., min_length=1)
    edge_cases: list[str] = Field(..., min_length=2)
    constraints: list[str] = Field(..., min_length=1)
    expected_modified_files: list[str] = Field(..., min_length=1)
    category: TaskCategory
    difficulty: DifficultyLevel
    estimated_completion_minutes: int = Field(..., ge=10, le=480)
    testing_requirements: list[str] = Field(..., min_length=2)

    # Provenance & reproducibility metadata
    source_opportunity_id: str | None = None
    generation_mode: Literal["llm", "deterministic_local"] = "deterministic_local"
    model_name: str = "deterministic-ast-v1"
    prompt_version: str = "v1.0"
    seed: int = 42
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class TaskGenerationRequest(BaseModel):
    """Request payload for generating coding tasks from a repository."""

    repo_path: str = Field(..., min_length=1)
    count: int = Field(default=3, ge=1, le=20)
    difficulties: list[DifficultyLevel] | None = None
    categories: list[TaskCategory] | None = None


class RejectedTaskRecord(BaseModel):
    """Record of a generated task rejected by structured/consistency validation."""

    task_title: str
    reasons: list[str] = Field(default_factory=list)


class TaskGenerationResult(BaseModel):
    """Output of Phase 3 TaskGenerator."""

    repository_name: str
    root_path: str
    total_generated: int = Field(ge=0)
    total_rejected: int = Field(ge=0)
    tasks: list[CodingTask] = Field(default_factory=list)
    rejected_tasks: list[RejectedTaskRecord] = Field(default_factory=list)
    generation_metadata: dict[str, str | int | float] = Field(default_factory=dict)
