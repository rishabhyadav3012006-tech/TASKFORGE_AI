"""Structured schemas for Phase 7 Task Quality & Diversity Engine."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field


class TaskPairSimilarity(BaseModel):
    """Pairwise semantic similarity measurement between two tasks."""

    task_a_id: str
    task_b_id: str
    similarity_score: float = Field(ge=0.0, le=1.0)
    is_duplicate: bool = False


class DiversityMetrics(BaseModel):
    """Transparent task diversity and duplication metrics."""

    diversity_score: float = Field(ge=0.0, le=100.0)
    avg_semantic_similarity: float = Field(ge=0.0, le=1.0)
    max_semantic_similarity: float = Field(ge=0.0, le=1.0)
    duplicate_pairs: list[TaskPairSimilarity] = Field(default_factory=list)
    duplicate_count: int = Field(ge=0)
    unique_affected_files_count: int = Field(ge=0)
    file_variation_ratio: float = Field(ge=0.0, le=1.0)
    category_entropy_score: float = Field(ge=0.0, le=1.0)
    difficulty_spread_score: float = Field(ge=0.0, le=1.0)
    behavior_variation_score: float = Field(ge=0.0, le=1.0)


class TaskQualityBreakdown(BaseModel):
    """Per-task quality evaluation with transparent component scores."""

    task_id: str
    requirement_completeness: float = Field(ge=0.0, le=100.0)
    acceptance_criteria_clarity: float = Field(ge=0.0, le=100.0)
    test_coverage_score: float = Field(ge=0.0, le=100.0)
    reference_solution_validity: float = Field(ge=0.0, le=100.0)
    repository_relevance: float = Field(ge=0.0, le=100.0)
    reproducibility_score: float = Field(ge=0.0, le=100.0)
    overall_quality_score: float = Field(ge=0.0, le=100.0)
    has_execution_evidence: bool = False


class ReliabilityMetrics(BaseModel):
    """Execution-evidence-backed reliability metrics."""

    reliability_score: float = Field(ge=0.0, le=100.0)
    has_execution_evidence: bool = False
    reference_pass_rate_pct: float = Field(ge=0.0, le=100.0)
    test_execution_consistency_pct: float = Field(ge=0.0, le=100.0)
    repeated_execution_match_pct: float = Field(ge=0.0, le=100.0)
    build_success_rate_pct: float = Field(ge=0.0, le=100.0)
    regression_pass_rate_pct: float = Field(ge=0.0, le=100.0)
    total_executions: int = Field(ge=0)


class QualityEvaluationReport(BaseModel):
    """Complete Phase 7 evaluation report."""

    repository_name: str
    total_tasks: int = Field(ge=0)
    diversity: DiversityMetrics
    task_qualities: list[TaskQualityBreakdown] = Field(default_factory=list)
    average_quality_score: float = Field(ge=0.0, le=100.0)
    reliability: ReliabilityMetrics
    evaluated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
