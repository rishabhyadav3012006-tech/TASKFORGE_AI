"""Structured schemas for Phase 2 Intelligent Coding Opportunity Detection."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

OpportunityCategory = Literal[
    "missing_functionality",
    "incomplete_implementation",
    "potential_improvement",
    "repeated_pattern",
    "error_handling_gap",
    "missing_validation",
    "performance_opportunity",
    "missing_test_coverage",
]

DifficultyLevel = Literal["easy", "medium", "hard"]


class EstimatedComplexity(BaseModel):
    """Estimated implementation complexity for a coding opportunity."""

    score: int = Field(..., ge=1, le=10, description="Complexity score from 1 (trivial) to 10 (architectural)")
    label: Literal["low", "medium", "high"]
    estimated_minutes: int = Field(..., ge=10)
    rationale: str


class CodingOpportunity(BaseModel):
    """A concrete, repository-grounded coding task opportunity."""

    opportunity_id: str
    title: str
    description: str
    category: OpportunityCategory
    difficulty: DifficultyLevel
    affected_files: list[str] = Field(default_factory=list, min_length=1)
    relevant_functions: list[str] = Field(default_factory=list)
    expected_behavior: str
    estimated_complexity: EstimatedComplexity
    evidence: list[str] = Field(default_factory=list)
    relevance_score: float = Field(default=0.8, ge=0.0, le=1.0)


class OpportunityDetectionReport(BaseModel):
    """Complete Phase 2 output returned by OpportunityDetector."""

    repository_name: str
    root_path: str
    total_opportunities: int = Field(ge=0)
    category_breakdown: dict[str, int] = Field(default_factory=dict)
    difficulty_breakdown: dict[str, int] = Field(default_factory=dict)
    opportunities: list[CodingOpportunity] = Field(default_factory=list)
