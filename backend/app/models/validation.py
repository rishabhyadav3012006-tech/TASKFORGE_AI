"""Structured schemas for Phase 6 Isolated Execution & Validation Engine."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

ValidationStatus = Literal["Passed", "Failed", "Partially Passed", "Execution Error"]


class IsolationConfig(BaseModel):
    """Security and resource-limit configuration for isolated test execution."""

    use_docker_if_available: bool = False
    timeout_seconds: int = Field(default=60, ge=5, le=300)
    memory_limit_mb: int = Field(default=512, ge=128, le=4096)
    network_disabled: bool = True
    install_dependencies: bool = False


class ExecutionStepLog(BaseModel):
    """Captured output and timing for a single pipeline step."""

    step_name: str
    command: str
    exit_code: int
    duration_ms: int = Field(ge=0)
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False


class TestRunSummary(BaseModel):
    """Parsed test execution counts."""

    framework: str = "pytest"
    total_tests: int = Field(default=0, ge=0)
    passed: int = Field(default=0, ge=0)
    failed: int = Field(default=0, ge=0)
    errors: int = Field(default=0, ge=0)
    skipped: int = Field(default=0, ge=0)
    pass_rate_pct: float = Field(default=0.0, ge=0.0, le=100.0)


class ValidationResult(BaseModel):
    """Complete Phase 6 validation result with execution metadata and logs."""

    execution_id: str
    task_id: str
    solution_id: str | None = None
    suite_id: str | None = None
    status: ValidationStatus
    static_analysis_passed: bool
    build_passed: bool
    tests_passed: bool
    test_summary: TestRunSummary
    step_logs: list[ExecutionStepLog] = Field(default_factory=list)
    workspace_destroyed: bool = True
    isolation_mode: Literal["docker_container", "restricted_subprocess"] = "restricted_subprocess"
    environment_metadata: dict[str, str | int | bool] = Field(default_factory=dict)
    executed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    duration_ms: int = Field(default=0, ge=0)
