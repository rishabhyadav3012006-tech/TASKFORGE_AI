"""Persistence helpers mapping domain schemas to normalized SQLAlchemy tables."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    QualityMetricRecord,
    ReferenceSolutionRecord,
    RepositoryAnalysisRecord,
    RepositoryRecord,
    RequirementRecord,
    TaskRecord,
    TestCaseRecord,
    TestExecutionRecord,
    ValidationResultRecord,
)
from app.models.analysis import RepositoryAnalysisReport
from app.models.quality import QualityEvaluationReport
from app.models.solutions import ReferenceSolution
from app.models.tasks import CodingTask
from app.models.tests import GeneratedTestSuite
from app.models.validation import ValidationResult


def save_repository_analysis(
    db: Session,
    report: RepositoryAnalysisReport,
    source_type: str = "local",
    owner_id: str | None = None,
) -> tuple[RepositoryRecord, RepositoryAnalysisRecord]:
    """Persist or update RepositoryRecord and store its RepositoryAnalysisRecord."""
    stmt = select(RepositoryRecord).where(
        RepositoryRecord.source_location == report.root_path,
        RepositoryRecord.owner_id == owner_id,
    )
    repo = db.scalar(stmt)
    if repo is None:
        repo = RepositoryRecord(
            id=f"repo_{uuid.uuid4().hex[:10]}",
            owner_id=owner_id,
            name=report.repository_name,
            source_type=source_type,
            source_location=report.root_path,
        )
        db.add(repo)
        db.flush()

    analysis = RepositoryAnalysisRecord(
        id=f"ana_{uuid.uuid4().hex[:10]}",
        repository_id=repo.id,
        architecture_style=report.report.architecture_style,
        total_files=report.scan.total_files,
        total_lines=report.scan.total_lines,
        api_surface_count=report.report.api_surface_count,
        data_model_count=report.report.data_model_count,
        report_json=report.model_dump(mode="json"),
    )
    db.add(analysis)
    db.commit()
    db.refresh(repo)
    db.refresh(analysis)
    return repo, analysis


def save_generated_tasks(
    db: Session,
    repo_id: str,
    tasks: list[CodingTask],
) -> list[TaskRecord]:
    """Persist CodingTasks and their normalized RequirementRecords."""
    saved: list[TaskRecord] = []
    for task in tasks:
        existing = db.get(TaskRecord, task.task_id)
        if existing is not None:
            saved.append(existing)
            continue

        record = TaskRecord(
            id=task.task_id,
            repository_id=repo_id,
            title=task.title,
            category=task.category,
            difficulty=task.difficulty,
            estimated_completion_minutes=task.estimated_completion_minutes,
            task_json=task.model_dump(mode="json"),
        )
        db.add(record)

        req_groups = [
            ("functional", task.functional_requirements),
            ("technical", task.technical_requirements),
            ("acceptance_criterion", task.acceptance_criteria),
            ("edge_case", task.edge_cases),
            ("testing", task.testing_requirements),
        ]
        for req_type, items in req_groups:
            for item in items:
                db.add(
                    RequirementRecord(
                        task_id=task.task_id,
                        requirement_type=req_type,
                        description=item,
                    )
                )
        saved.append(record)

    db.commit()
    return saved


def save_reference_solution(
    db: Session, solution: ReferenceSolution
) -> ReferenceSolutionRecord:
    """Persist a ReferenceSolutionRecord."""
    record = db.get(ReferenceSolutionRecord, solution.solution_id)
    if record is None:
        record = ReferenceSolutionRecord(
            id=solution.solution_id,
            task_id=solution.task_id,
            accepted=solution.accepted,
            explanation=solution.explanation,
            solution_json=solution.model_dump(mode="json"),
        )
        db.add(record)
    else:
        record.accepted = solution.accepted
        record.explanation = solution.explanation
        record.solution_json = solution.model_dump(mode="json")
    db.commit()
    db.refresh(record)
    return record


def save_test_suite(db: Session, suite: GeneratedTestSuite) -> TestExecutionRecord:
    """Persist TestCaseRecords and TestExecutionRecord for a generated test suite."""
    for tc in suite.test_cases:
        if db.get(TestCaseRecord, tc.test_id) is None:
            db.add(
                TestCaseRecord(
                    id=tc.test_id,
                    task_id=suite.task_id,
                    name=tc.name,
                    test_type=tc.test_type,
                    scenario_category=tc.scenario_category,
                    target_file=tc.target_file,
                    covered_requirements=tc.covered_requirements,
                )
            )

    exec_record = db.get(TestExecutionRecord, suite.suite_id)
    if exec_record is None:
        exec_record = TestExecutionRecord(
            id=suite.suite_id,
            task_id=suite.task_id,
            requirement_coverage_pct=suite.coverage_report.requirement_coverage_pct,
            suite_json=suite.model_dump(mode="json"),
        )
        db.add(exec_record)
    else:
        exec_record.requirement_coverage_pct = suite.coverage_report.requirement_coverage_pct
        exec_record.suite_json = suite.model_dump(mode="json")

    db.commit()
    db.refresh(exec_record)
    return exec_record


def save_validation_result(
    db: Session, result: ValidationResult
) -> ValidationResultRecord:
    """Persist a ValidationResultRecord."""
    record = ValidationResultRecord(
        id=result.execution_id,
        task_id=result.task_id,
        solution_id=result.solution_id,
        suite_id=result.suite_id,
        status=result.status,
        pass_rate_pct=result.test_summary.pass_rate_pct,
        duration_ms=result.duration_ms,
        result_json=result.model_dump(mode="json"),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def save_quality_metrics(
    db: Session, report: QualityEvaluationReport
) -> QualityMetricRecord:
    """Persist a QualityMetricRecord snapshot."""
    record = QualityMetricRecord(
        id=f"qm_{uuid.uuid4().hex[:10]}",
        repository_name=report.repository_name,
        total_tasks=report.total_tasks,
        diversity_score=report.diversity.diversity_score,
        average_quality_score=report.average_quality_score,
        reliability_score=report.reliability.reliability_score,
        duplicate_count=report.diversity.duplicate_count,
        report_json=report.model_dump(mode="json"),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record
