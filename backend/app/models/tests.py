"""Structured schemas for Phase 5 Automated Test Generation."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

TestType = Literal["unit", "integration", "api", "frontend_component", "e2e"]
ScenarioCategory = Literal[
    "happy_path", "boundary", "invalid_input", "error_handling", "regression"
]


class TestCaseSpec(BaseModel):
    """Metadata and traceability record for a single generated test case."""

    test_id: str
    name: str
    test_type: TestType
    target_file: str
    description: str
    covered_requirements: list[str] = Field(default_factory=list)
    scenario_category: ScenarioCategory


class GeneratedTestFile(BaseModel):
    """Executable test file produced by AutomatedTestGenerator."""

    file_path: str
    framework: Literal["pytest", "vitest", "jest", "playwright"]
    test_type: TestType
    content: str = Field(..., min_length=1)
    test_count: int = Field(ge=1)


class RequirementTraceabilityEntry(BaseModel):
    """Maps a single task requirement/criterion/edge-case to generated test cases."""

    requirement: str
    requirement_type: Literal["functional", "acceptance_criterion", "edge_case"]
    linked_test_ids: list[str] = Field(default_factory=list)
    linked_test_names: list[str] = Field(default_factory=list)
    is_covered: bool = False


class TestCoverageReport(BaseModel):
    """Requirement traceability and scenario coverage summary."""

    total_requirements: int = Field(ge=0)
    covered_requirements: int = Field(ge=0)
    requirement_coverage_pct: float = Field(ge=0.0, le=100.0)
    scenario_counts: dict[str, int] = Field(default_factory=dict)
    test_type_counts: dict[str, int] = Field(default_factory=dict)
    traceability_matrix: list[RequirementTraceabilityEntry] = Field(default_factory=list)
    uncovered_requirements: list[str] = Field(default_factory=list)


class GeneratedTestSuite(BaseModel):
    """Complete Phase 5 output for a CodingTask."""

    suite_id: str
    task_id: str
    test_files: list[GeneratedTestFile] = Field(default_factory=list)
    test_cases: list[TestCaseSpec] = Field(default_factory=list)
    coverage_report: TestCoverageReport
    metadata: dict[str, str | int | float] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
