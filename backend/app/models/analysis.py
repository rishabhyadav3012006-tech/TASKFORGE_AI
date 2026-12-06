"""Structured schemas for Phase 1 Repository Inspection & Project Architecture."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

FileRole = Literal["source", "test", "config", "docs", "migration", "asset", "other"]


class ScannedFile(BaseModel):
    """Metadata for a single scanned file in the repository."""

    path: str = Field(..., description="POSIX-style relative path from repository root")
    name: str
    extension: str
    size_bytes: int = Field(ge=0)
    line_count: int = Field(ge=0)
    language: str
    role: FileRole


class FileTreeNode(BaseModel):
    """Recursive directory/file tree node."""

    name: str
    path: str
    node_type: Literal["directory", "file"]
    language: str | None = None
    size_bytes: int | None = None
    children: list[FileTreeNode] = Field(default_factory=list)


class LanguageStat(BaseModel):
    """Aggregated statistics for a detected programming language."""

    language: str
    file_count: int = Field(ge=0)
    line_count: int = Field(ge=0)
    total_bytes: int = Field(ge=0)
    percentage: float = Field(ge=0.0, le=100.0)


class ScanResult(BaseModel):
    """Output of FileScanner."""

    root_path: str
    total_files: int = Field(ge=0)
    total_directories: int = Field(ge=0)
    total_lines: int = Field(ge=0)
    total_bytes: int = Field(ge=0)
    languages: list[LanguageStat] = Field(default_factory=list)
    files: list[ScannedFile] = Field(default_factory=list)
    file_tree: FileTreeNode


class DependencyItem(BaseModel):
    """A single declared package dependency."""

    name: str
    version_spec: str = "*"
    scope: Literal["runtime", "dev", "optional", "peer"] = "runtime"
    ecosystem: str


class PackageManifest(BaseModel):
    """Parsed package configuration file."""

    path: str
    ecosystem: str
    package_name: str | None = None
    version: str | None = None
    scripts: dict[str, str] = Field(default_factory=dict)
    dependencies: list[DependencyItem] = Field(default_factory=list)


class FrameworkInfo(BaseModel):
    """Detected framework or major library."""

    name: str
    category: Literal[
        "backend",
        "frontend",
        "fullstack",
        "database",
        "testing",
        "styling",
        "tooling",
        "ai",
        "queue",
    ]
    ecosystem: str
    evidence: str


class DependencyReport(BaseModel):
    """Output of DependencyAnalyzer."""

    manifests: list[PackageManifest] = Field(default_factory=list)
    frameworks: list[FrameworkInfo] = Field(default_factory=list)
    total_dependencies: int = Field(ge=0)


class EntryPoint(BaseModel):
    """Detected frontend or backend application entry point."""

    path: str
    kind: Literal["backend", "frontend", "cli", "worker"]
    framework: str | None = None
    symbol: str | None = None
    reason: str


class ApiEndpoint(BaseModel):
    """Detected HTTP API route."""

    method: str
    path: str
    handler: str
    file_path: str
    line_number: int = Field(ge=1)
    framework: str


class ModelField(BaseModel):
    """Field or column in a detected database model or schema."""

    name: str
    field_type: str
    nullable: bool = False


class DatabaseModel(BaseModel):
    """Detected database model, ORM table, or validation schema."""

    name: str
    kind: Literal["orm_model", "pydantic_schema", "prisma_model", "ts_interface"]
    file_path: str
    line_number: int = Field(ge=1)
    table_name: str | None = None
    fields: list[ModelField] = Field(default_factory=list)


class TestFileInfo(BaseModel):
    """Information about a detected automated test file."""

    path: str
    framework: str
    test_count: int = Field(ge=0)
    test_names: list[str] = Field(default_factory=list)


class TestSuiteSummary(BaseModel):
    """Summary of automated tests in the repository."""

    total_test_files: int = Field(ge=0)
    total_test_cases: int = Field(ge=0)
    frameworks: list[str] = Field(default_factory=list)
    test_files: list[TestFileInfo] = Field(default_factory=list)
    untested_source_modules: list[str] = Field(default_factory=list)


class ExtensionPoint(BaseModel):
    """Detected feature extension point or improvement opportunity."""

    title: str
    category: Literal[
        "feature_extension",
        "missing_tests",
        "error_handling",
        "validation",
        "todo_marker",
        "architecture",
    ]
    file_path: str
    line_number: int | None = None
    description: str
    affected_symbols: list[str] = Field(default_factory=list)


class ArchitectureMap(BaseModel):
    """Output of ArchitectureMapper."""

    entry_points: list[EntryPoint] = Field(default_factory=list)
    api_endpoints: list[ApiEndpoint] = Field(default_factory=list)
    database_models: list[DatabaseModel] = Field(default_factory=list)
    tests: TestSuiteSummary
    extension_points: list[ExtensionPoint] = Field(default_factory=list)


class TaskOpportunitySeed(BaseModel):
    """Preliminary coding-task opportunity surfaced in the architecture report."""

    title: str
    category: str
    rationale: str
    affected_files: list[str] = Field(default_factory=list)
    suggested_difficulty: Literal["easy", "medium", "hard"] = "medium"


class CodebaseReport(BaseModel):
    """Human- and machine-readable architecture report."""

    repository_name: str
    summary: str
    architecture_style: str
    primary_languages: list[str] = Field(default_factory=list)
    detected_frameworks: list[str] = Field(default_factory=list)
    entry_points_summary: list[str] = Field(default_factory=list)
    api_surface_count: int = Field(ge=0)
    data_model_count: int = Field(ge=0)
    test_coverage_status: str
    task_opportunities: list[TaskOpportunitySeed] = Field(default_factory=list)
    markdown_report: str


class GitMetadata(BaseModel):
    """Read-only git repository metadata if .git is present."""

    is_git_repo: bool = False
    branch: str | None = None
    commit_hash: str | None = None


class RepositoryAnalysisReport(BaseModel):
    """Complete Phase 1 output returned by RepositoryAnalyzer."""

    repository_id: str | None = None
    repository_name: str
    root_path: str
    analyzed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    git: GitMetadata = Field(default_factory=GitMetadata)
    scan: ScanResult
    dependencies: DependencyReport
    architecture: ArchitectureMap
    report: CodebaseReport
