"""Normalized SQLAlchemy ORM tables for TASKFORGE AI (Phase 9)."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class User(Base):
    """Registered platform user."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(32), default="developer")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    repositories: Mapped[list[RepositoryRecord]] = relationship(back_populates="owner")


class RepositoryRecord(Base):
    """Analyzed source repository."""

    __tablename__ = "repositories"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(255), index=True)
    source_type: Mapped[str] = mapped_column(String(32), default="local")  # local | github | zip
    source_location: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    owner: Mapped[User | None] = relationship(back_populates="repositories")
    analyses: Mapped[list[RepositoryAnalysisRecord]] = relationship(
        back_populates="repository", cascade="all, delete-orphan"
    )
    tasks: Mapped[list[TaskRecord]] = relationship(
        back_populates="repository", cascade="all, delete-orphan"
    )


class RepositoryAnalysisRecord(Base):
    """Persisted Phase 1 architecture analysis report."""

    __tablename__ = "repository_analyses"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    repository_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    architecture_style: Mapped[str] = mapped_column(String(255))
    total_files: Mapped[int] = mapped_column(Integer)
    total_lines: Mapped[int] = mapped_column(Integer)
    api_surface_count: Mapped[int] = mapped_column(Integer)
    data_model_count: Mapped[int] = mapped_column(Integer)
    report_json: Mapped[dict] = mapped_column(JSON)
    analyzed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    repository: Mapped[RepositoryRecord] = relationship(back_populates="analyses")


class TaskRecord(Base):
    """Persisted Phase 3 coding task."""

    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    repository_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(500))
    category: Mapped[str] = mapped_column(String(64), index=True)
    difficulty: Mapped[str] = mapped_column(String(32), index=True)
    estimated_completion_minutes: Mapped[int] = mapped_column(Integer)
    task_json: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    repository: Mapped[RepositoryRecord] = relationship(back_populates="tasks")
    requirements: Mapped[list[RequirementRecord]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )
    solutions: Mapped[list[ReferenceSolutionRecord]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )
    test_cases: Mapped[list[TestCaseRecord]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )
    test_executions: Mapped[list[TestExecutionRecord]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )
    validations: Mapped[list[ValidationResultRecord]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )


class RequirementRecord(Base):
    """Normalized requirement, acceptance criterion, or edge case linked to a task."""

    __tablename__ = "requirements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("tasks.id", ondelete="CASCADE"), index=True
    )
    requirement_type: Mapped[str] = mapped_column(
        String(32)
    )  # functional | technical | acceptance_criterion | edge_case | testing
    description: Mapped[str] = mapped_column(Text)

    task: Mapped[TaskRecord] = relationship(back_populates="requirements")


class ReferenceSolutionRecord(Base):
    """Persisted Phase 4 reference solution."""

    __tablename__ = "reference_solutions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    task_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("tasks.id", ondelete="CASCADE"), index=True
    )
    accepted: Mapped[bool] = mapped_column(Boolean, default=False)
    explanation: Mapped[str] = mapped_column(Text)
    solution_json: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    task: Mapped[TaskRecord] = relationship(back_populates="solutions")


class TestCaseRecord(Base):
    """Normalized Phase 5 test case metadata linked to a task."""

    __tablename__ = "test_cases"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    task_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("tasks.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(255))
    test_type: Mapped[str] = mapped_column(String(32))
    scenario_category: Mapped[str] = mapped_column(String(32))
    target_file: Mapped[str] = mapped_column(String(500))
    covered_requirements: Mapped[list] = mapped_column(JSON, default=list)

    task: Mapped[TaskRecord] = relationship(back_populates="test_cases")


class TestExecutionRecord(Base):
    """Persisted Phase 5 generated test suite and execution logs."""

    __tablename__ = "test_executions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    task_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("tasks.id", ondelete="CASCADE"), index=True
    )
    requirement_coverage_pct: Mapped[float] = mapped_column(Float, default=0.0)
    suite_json: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    task: Mapped[TaskRecord] = relationship(back_populates="test_executions")


class ValidationResultRecord(Base):
    """Persisted Phase 6 isolated execution & validation outcome."""

    __tablename__ = "validation_results"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    task_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("tasks.id", ondelete="CASCADE"), index=True
    )
    solution_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    suite_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    pass_rate_pct: Mapped[float] = mapped_column(Float, default=0.0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    result_json: Mapped[dict] = mapped_column(JSON)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    task: Mapped[TaskRecord] = relationship(back_populates="validations")


class QualityMetricRecord(Base):
    """Persisted Phase 7 quality, diversity, and reliability snapshot."""

    __tablename__ = "quality_metrics"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    repository_name: Mapped[str] = mapped_column(String(255), index=True)
    total_tasks: Mapped[int] = mapped_column(Integer)
    diversity_score: Mapped[float] = mapped_column(Float)
    average_quality_score: Mapped[float] = mapped_column(Float)
    reliability_score: Mapped[float] = mapped_column(Float)
    duplicate_count: Mapped[int] = mapped_column(Integer)
    report_json: Mapped[dict] = mapped_column(JSON)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
