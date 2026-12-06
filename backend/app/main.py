"""FastAPI application entry point for TASKFORGE AI."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import uuid
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.security import (
    create_access_token,
    get_current_user,
    get_optional_user,
    hash_password,
    verify_password,
)
from app.db.database import get_db, init_db
from app.db.models import (
    ReferenceSolutionRecord,
    RepositoryAnalysisRecord,
    RepositoryRecord,
    TaskRecord,
    TestExecutionRecord,
    User,
    ValidationResultRecord,
)
from app.db.repository import (
    save_generated_tasks,
    save_quality_metrics,
    save_reference_solution,
    save_repository_analysis,
    save_test_suite,
    save_validation_result,
)
from app.models.analysis import RepositoryAnalysisReport
from app.models.opportunities import OpportunityDetectionReport
from app.models.quality import QualityEvaluationReport
from app.models.solutions import ReferenceSolution
from app.models.tasks import CodingTask, TaskGenerationRequest, TaskGenerationResult
from app.models.tests import GeneratedTestSuite
from app.models.validation import IsolationConfig, ValidationResult
from app.services.analyzer import RepositoryAnalyzer
from app.services.execution import IsolatedExecutionEngine
from app.services.opportunity_detector import OpportunityDetector
from app.services.quality import QualityDiversityEngine
from app.services.solution_generator import ReferenceSolutionGenerator
from app.services.task_generator import TaskGenerator
from app.services.test_generator import AutomatedTestGenerator

settings = get_settings()
logger = configure_logging(settings.log_level)
INGEST_ROOT = Path(tempfile.gettempdir()) / "taskforge_repos"
INGEST_ROOT.mkdir(parents=True, exist_ok=True)
init_db()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    logger.info("TASKFORGE AI backend initialized (env=%s)", settings.app_env)
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Intelligent Coding Task Generation & Validation Platform",
    lifespan=lifespan,
)
cors_origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials="*" not in cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str
    full_name: str


class AnalyzeRequest(BaseModel):
    repo_path: str = Field(..., min_length=1, description="Local filesystem path to repository")


class GitHubAnalyzeRequest(BaseModel):
    github_url: str = Field(..., min_length=10)


class ReferenceSolutionRequest(BaseModel):
    repo_path: str = Field(..., min_length=1)
    task: CodingTask


class GenerateTestsRequest(BaseModel):
    repo_path: str = Field(..., min_length=1)
    task: CodingTask
    reference_solution: ReferenceSolution | None = None


class ValidateTaskRequest(BaseModel):
    repo_path: str = Field(..., min_length=1)
    task: CodingTask
    reference_solution: ReferenceSolution
    test_suite: GeneratedTestSuite
    isolation_config: IsolationConfig | None = None


class EvaluateQualityRequest(BaseModel):
    repository_name: str = Field(..., min_length=1)
    tasks: list[CodingTask]
    analysis: RepositoryAnalysisReport | None = None
    solutions: list[ReferenceSolution] | None = None
    test_suites: list[GeneratedTestSuite] | None = None
    validations: list[ValidationResult] | None = None


class OverviewAnalyticsResponse(BaseModel):
    total_repositories: int
    total_tasks: int
    validated_tasks: int
    reference_solution_success_rate_pct: float
    avg_test_pass_rate_pct: float
    latest_diversity_score: float | None = None


def _ensure_repo_access(repo: RepositoryRecord, user: User | None) -> None:
    if repo.owner_id is not None and (user is None or repo.owner_id != user.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")


def _get_task_and_repo(
    db: Session, task_id: str, user: User | None
) -> tuple[TaskRecord, RepositoryRecord, CodingTask]:
    task_rec = db.get(TaskRecord, task_id)
    if task_rec is None:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found")
    repo_rec = db.get(RepositoryRecord, task_rec.repository_id)
    if repo_rec is None:
        raise HTTPException(status_code=404, detail="Parent repository not found")
    _ensure_repo_access(repo_rec, user)
    return task_rec, repo_rec, CodingTask(**task_rec.task_json)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Basic service health check."""
    return {"status": "ok", "service": settings.app_name}


@app.post("/api/auth/register", response_model=AuthResponse, status_code=201)
def register_user(
    payload: RegisterRequest, db: Annotated[Session, Depends(get_db)]
) -> AuthResponse:
    """Register a new platform user."""
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Email is already registered")
    user = User(
        id=f"usr_{uuid.uuid4().hex[:10]}",
        email=payload.email.lower(),
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    token = create_access_token(user.id, user.email)
    return AuthResponse(
        access_token=token,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
    )


@app.post("/api/auth/login", response_model=AuthResponse)
def login_user(
    payload: LoginRequest, db: Annotated[Session, Depends(get_db)]
) -> AuthResponse:
    """Authenticate an existing user and issue a bearer token."""
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token(user.id, user.email)
    return AuthResponse(
        access_token=token,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
    )


@app.get("/api/auth/me")
def get_me(user: Annotated[User, Depends(get_current_user)]) -> dict[str, str]:
    """Return the authenticated user's profile."""
    return {"user_id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role}


@app.post("/api/repositories/analyze", response_model=RepositoryAnalysisReport)
def analyze_repository(
    payload: AnalyzeRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User | None, Depends(get_optional_user)],
) -> RepositoryAnalysisReport:
    """Analyze an existing repository in read-only mode and persist the report."""
    analyzer = RepositoryAnalyzer()
    try:
        report = analyzer.analyze(payload.repo_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    repo_rec, _ = save_repository_analysis(
        db, report, source_type="local", owner_id=user.id if user else None
    )
    report.repository_id = repo_rec.id
    return report


@app.post("/api/repositories/upload", response_model=RepositoryAnalysisReport)
async def upload_repository_zip(
    file: Annotated[UploadFile, File(...)],
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User | None, Depends(get_optional_user)],
) -> RepositoryAnalysisReport:
    """Extract an uploaded ZIP archive safely, analyze, and persist."""
    if not file.filename or not file.filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Only .zip archives are supported")

    target_dir = INGEST_ROOT / f"zip_{uuid.uuid4().hex[:10]}"
    target_dir.mkdir(parents=True, exist_ok=True)
    zip_path = target_dir / "upload.zip"

    try:
        content = await file.read()
        zip_path.write_bytes(content)
        extract_dir = target_dir / "repo"
        extract_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.infolist():
                member_path = (extract_dir / member.filename).resolve()
                if extract_dir.resolve() not in member_path.parents and member_path != extract_dir.resolve():
                    raise HTTPException(status_code=400, detail="Invalid ZIP path entry")
            zf.extractall(extract_dir)

        entries = [p for p in extract_dir.iterdir() if p.name != "__MACOSX"]
        repo_root = entries[0] if len(entries) == 1 and entries[0].is_dir() else extract_dir
        report = RepositoryAnalyzer().analyze(repo_root)
        repo_rec, _ = save_repository_analysis(
            db, report, source_type="zip", owner_id=user.id if user else None
        )
        report.repository_id = repo_rec.id
        return report
    except zipfile.BadZipFile as exc:
        shutil.rmtree(target_dir, ignore_errors=True)
        raise HTTPException(status_code=400, detail="Invalid or corrupted ZIP archive") from exc
    except ValueError as exc:
        shutil.rmtree(target_dir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/repositories/github", response_model=RepositoryAnalysisReport)
def analyze_github_repository(
    payload: GitHubAnalyzeRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User | None, Depends(get_optional_user)],
) -> RepositoryAnalysisReport:
    """Shallow-clone a public GitHub repository and persist analysis."""
    url = payload.github_url.strip()
    if not url.startswith(("https://github.com/", "http://github.com/")):
        raise HTTPException(status_code=400, detail="URL must start with https://github.com/")

    target_dir = INGEST_ROOT / f"gh_{uuid.uuid4().hex[:10]}"
    proc = subprocess.run(
        ["git", "clone", "--depth", "1", url, str(target_dir)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if proc.returncode != 0:
        shutil.rmtree(target_dir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"Git clone failed: {proc.stderr.strip()}")
    report = RepositoryAnalyzer().analyze(target_dir)
    repo_rec, _ = save_repository_analysis(
        db, report, source_type="github", owner_id=user.id if user else None
    )
    report.repository_id = repo_rec.id
    return report


@app.get("/api/repositories/{repo_id}/report", response_model=RepositoryAnalysisReport)
def get_repository_report(
    repo_id: str,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User | None, Depends(get_optional_user)],
) -> RepositoryAnalysisReport:
    """Retrieve the latest persisted architecture report for a repository."""
    repo = db.get(RepositoryRecord, repo_id)
    if repo is None:
        raise HTTPException(status_code=404, detail=f"Repository '{repo_id}' not found")
    _ensure_repo_access(repo, user)

    analysis = db.scalar(
        select(RepositoryAnalysisRecord)
        .where(RepositoryAnalysisRecord.repository_id == repo_id)
        .order_by(RepositoryAnalysisRecord.analyzed_at.desc())
    )
    if analysis is None:
        raise HTTPException(status_code=404, detail="Analysis report not found")
    report = RepositoryAnalysisReport(**analysis.report_json)
    report.repository_id = repo.id
    return report


@app.post("/api/opportunities/detect", response_model=OpportunityDetectionReport)
def detect_opportunities(payload: AnalyzeRequest) -> OpportunityDetectionReport:
    """Detect repository-grounded coding task opportunities (Phase 2)."""
    detector = OpportunityDetector()
    try:
        return detector.detect_from_path(payload.repo_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/tasks/generate", response_model=TaskGenerationResult)
def generate_tasks(
    payload: TaskGenerationRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User | None, Depends(get_optional_user)],
) -> TaskGenerationResult:
    """Generate validated coding tasks from a repository and persist them."""
    analyzer = RepositoryAnalyzer()
    try:
        analysis = analyzer.analyze(payload.repo_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    repo_rec, _ = save_repository_analysis(
        db, analysis, source_type="local", owner_id=user.id if user else None
    )
    opp_report = OpportunityDetector(analyzer).detect(analysis)
    result = TaskGenerator(analyzer).generate(
        analysis=analysis,
        opportunity_report=opp_report,
        count=payload.count,
        difficulties=payload.difficulties,
        categories=payload.categories,
    )
    save_generated_tasks(db, repo_rec.id, result.tasks)
    return result


@app.get("/api/tasks", response_model=list[CodingTask])
def list_tasks(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User | None, Depends(get_optional_user)],
    difficulty: Annotated[str | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
    repository_id: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[CodingTask]:
    """List persisted coding tasks with optional filters."""
    stmt = (
        select(TaskRecord)
        .join(RepositoryRecord, TaskRecord.repository_id == RepositoryRecord.id)
        .order_by(TaskRecord.created_at.desc())
    )
    if user is not None:
        stmt = stmt.where(
            (RepositoryRecord.owner_id == user.id) | (RepositoryRecord.owner_id.is_(None))
        )
    else:
        stmt = stmt.where(RepositoryRecord.owner_id.is_(None))
    if difficulty:
        stmt = stmt.where(TaskRecord.difficulty == difficulty)
    if category:
        stmt = stmt.where(TaskRecord.category == category)
    if repository_id:
        stmt = stmt.where(TaskRecord.repository_id == repository_id)

    records = db.scalars(stmt).all()
    tasks = [CodingTask(**r.task_json) for r in records]
    if search:
        q = search.lower()
        tasks = [
            t
            for t in tasks
            if q in t.title.lower() or q in t.problem_statement.lower()
        ]
    return tasks


@app.get("/api/tasks/{task_id}", response_model=CodingTask)
def get_task(
    task_id: str,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User | None, Depends(get_optional_user)],
) -> CodingTask:
    """Retrieve a single persisted CodingTask by ID."""
    _, _, task = _get_task_and_repo(db, task_id, user)
    return task


@app.post("/api/tasks/{task_id}/reference-solution", response_model=ReferenceSolution)
def generate_reference_solution_for_task(
    task_id: str,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User | None, Depends(get_optional_user)],
) -> ReferenceSolution:
    """Generate, verify, and persist a reference solution for a persisted task."""
    _, repo_rec, task = _get_task_and_repo(db, task_id, user)
    solution = ReferenceSolutionGenerator().generate(
        repo_path=repo_rec.source_location, task=task
    )
    save_reference_solution(db, solution)
    return solution


@app.post("/api/tasks/reference-solution", response_model=ReferenceSolution)
def generate_reference_solution(payload: ReferenceSolutionRequest) -> ReferenceSolution:
    """Generate and verify a reference implementation for a CodingTask (stateless)."""
    generator = ReferenceSolutionGenerator()
    try:
        return generator.generate(repo_path=payload.repo_path, task=payload.task)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/tasks/{task_id}/generate-tests", response_model=GeneratedTestSuite)
def generate_tests_for_task(
    task_id: str,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User | None, Depends(get_optional_user)],
) -> GeneratedTestSuite:
    """Generate and persist automated tests for a persisted task."""
    _, repo_rec, task = _get_task_and_repo(db, task_id, user)
    sol_rec = db.scalar(
        select(ReferenceSolutionRecord)
        .where(ReferenceSolutionRecord.task_id == task_id)
        .order_by(ReferenceSolutionRecord.created_at.desc())
    )
    ref_sol = ReferenceSolution(**sol_rec.solution_json) if sol_rec else None
    suite = AutomatedTestGenerator().generate(
        repo_path=repo_rec.source_location, task=task, reference_solution=ref_sol
    )
    save_test_suite(db, suite)
    return suite


@app.post("/api/tasks/generate-tests", response_model=GeneratedTestSuite)
def generate_tests(payload: GenerateTestsRequest) -> GeneratedTestSuite:
    """Generate automated tests and a traceability coverage report (stateless)."""
    generator = AutomatedTestGenerator()
    try:
        return generator.generate(
            repo_path=payload.repo_path,
            task=payload.task,
            reference_solution=payload.reference_solution,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/tasks/{task_id}/validate", response_model=ValidationResult)
def validate_persisted_task(
    task_id: str,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User | None, Depends(get_optional_user)],
) -> ValidationResult:
    """Run isolated execution & validation for a persisted task using its stored solution & tests."""
    _, repo_rec, task = _get_task_and_repo(db, task_id, user)
    sol_rec = db.scalar(
        select(ReferenceSolutionRecord)
        .where(ReferenceSolutionRecord.task_id == task_id)
        .order_by(ReferenceSolutionRecord.created_at.desc())
    )
    if sol_rec is None:
        raise HTTPException(
            status_code=400, detail="Generate a reference solution before validating."
        )
    suite_rec = db.scalar(
        select(TestExecutionRecord)
        .where(TestExecutionRecord.task_id == task_id)
        .order_by(TestExecutionRecord.created_at.desc())
    )
    if suite_rec is None:
        raise HTTPException(
            status_code=400, detail="Generate a test suite before validating."
        )

    result = IsolatedExecutionEngine().validate(
        repo_path=repo_rec.source_location,
        task=task,
        reference_solution=ReferenceSolution(**sol_rec.solution_json),
        test_suite=GeneratedTestSuite(**suite_rec.suite_json),
    )
    save_validation_result(db, result)
    return result


@app.post("/api/tasks/validate", response_model=ValidationResult)
def validate_task(payload: ValidateTaskRequest) -> ValidationResult:
    """Execute generated solution and tests in an isolated workspace (stateless)."""
    engine = IsolatedExecutionEngine()
    try:
        return engine.validate(
            repo_path=payload.repo_path,
            task=payload.task,
            reference_solution=payload.reference_solution,
            test_suite=payload.test_suite,
            config=payload.isolation_config,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/tasks/{task_id}/results")
def get_task_results(
    task_id: str,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User | None, Depends(get_optional_user)],
) -> dict:
    """Return persisted validation results, reference solution, and test suite for a task."""
    _, _, task = _get_task_and_repo(db, task_id, user)
    sol_rec = db.scalar(
        select(ReferenceSolutionRecord)
        .where(ReferenceSolutionRecord.task_id == task_id)
        .order_by(ReferenceSolutionRecord.created_at.desc())
    )
    suite_rec = db.scalar(
        select(TestExecutionRecord)
        .where(TestExecutionRecord.task_id == task_id)
        .order_by(TestExecutionRecord.created_at.desc())
    )
    val_recs = db.scalars(
        select(ValidationResultRecord)
        .where(ValidationResultRecord.task_id == task_id)
        .order_by(ValidationResultRecord.executed_at.desc())
    ).all()
    return {
        "task_id": task.task_id,
        "reference_solution": sol_rec.solution_json if sol_rec else None,
        "test_suite": suite_rec.suite_json if suite_rec else None,
        "validations": [v.result_json for v in val_recs],
    }


@app.get("/api/analytics/overview", response_model=OverviewAnalyticsResponse)
def get_overview_analytics(
    db: Annotated[Session, Depends(get_db)],
) -> OverviewAnalyticsResponse:
    """Compute live overview analytics from persisted database records."""
    repos = db.scalars(select(RepositoryRecord)).all()
    tasks = db.scalars(select(TaskRecord)).all()
    solutions = db.scalars(select(ReferenceSolutionRecord)).all()
    validations = db.scalars(select(ValidationResultRecord)).all()

    validated_ids = {v.task_id for v in validations if v.status == "Passed"}
    sol_success = (
        round((sum(1 for s in solutions if s.accepted) / len(solutions)) * 100.0, 2)
        if solutions
        else 0.0
    )
    avg_pass = (
        round(sum(v.pass_rate_pct for v in validations) / len(validations), 2)
        if validations
        else 0.0
    )

    diversity_score: float | None = None
    if tasks:
        eval_report = QualityDiversityEngine().evaluate(
            repository_name="overview",
            tasks=[CodingTask(**t.task_json) for t in tasks],
            solutions=[ReferenceSolution(**s.solution_json) for s in solutions],
            validations=[ValidationResult(**v.result_json) for v in validations],
        )
        diversity_score = eval_report.diversity.diversity_score

    return OverviewAnalyticsResponse(
        total_repositories=len(repos),
        total_tasks=len(tasks),
        validated_tasks=len(validated_ids),
        reference_solution_success_rate_pct=sol_success,
        avg_test_pass_rate_pct=avg_pass,
        latest_diversity_score=diversity_score,
    )


@app.get("/api/analytics/diversity", response_model=QualityEvaluationReport)
def get_diversity_analytics(
    db: Annotated[Session, Depends(get_db)],
) -> QualityEvaluationReport:
    """Evaluate diversity, quality, and reliability across persisted tasks and persist snapshot."""
    tasks = [CodingTask(**t.task_json) for t in db.scalars(select(TaskRecord)).all()]
    solutions = [
        ReferenceSolution(**s.solution_json)
        for s in db.scalars(select(ReferenceSolutionRecord)).all()
    ]
    suites = [
        GeneratedTestSuite(**e.suite_json)
        for e in db.scalars(select(TestExecutionRecord)).all()
    ]
    validations = [
        ValidationResult(**v.result_json)
        for v in db.scalars(select(ValidationResultRecord)).all()
    ]
    report = QualityDiversityEngine().evaluate(
        repository_name="persisted-workspace",
        tasks=tasks,
        solutions=solutions,
        test_suites=suites,
        validations=validations,
    )
    if tasks:
        save_quality_metrics(db, report)
    return report


@app.post("/api/analytics/evaluate", response_model=QualityEvaluationReport)
def evaluate_quality_and_diversity(
    payload: EvaluateQualityRequest,
) -> QualityEvaluationReport:
    """Evaluate task diversity, quality, and execution-backed reliability (stateless)."""
    engine = QualityDiversityEngine()
    return engine.evaluate(
        repository_name=payload.repository_name,
        tasks=payload.tasks,
        analysis=payload.analysis,
        solutions=payload.solutions,
        test_suites=payload.test_suites,
        validations=payload.validations,
    )


@app.get("/api/executions/history", response_model=list[ValidationResult])
def get_execution_history(
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[ValidationResult]:
    """Return chronological isolated validation execution history from database."""
    records = db.scalars(
        select(ValidationResultRecord)
        .order_by(ValidationResultRecord.executed_at.desc())
        .limit(limit)
    ).all()
    return [ValidationResult(**r.result_json) for r in records]
