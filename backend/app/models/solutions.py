"""Structured schemas for Phase 4 Reference Solution Generator."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field


class FileChange(BaseModel):
    """Represents a single modified or created file in a reference solution."""

    file_path: str = Field(..., min_length=1)
    action: Literal["modify", "create"] = "modify"
    original_content: str | None = None
    updated_content: str = Field(..., min_length=1)
    diff_summary: str = ""


class SolutionVerificationResult(BaseModel):
    """Compilation, integration, and requirement-satisfaction checks for a reference solution."""

    compiles: bool = False
    imports_valid: bool = False
    scope_valid: bool = False
    preserves_existing_symbols: bool = False
    requirement_checks: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class ReferenceSolution(BaseModel):
    """Complete reference implementation for a generated CodingTask."""

    solution_id: str
    task_id: str
    implementation_files: list[FileChange] = Field(default_factory=list)
    modified_files: list[str] = Field(default_factory=list)
    explanation: str
    dependency_changes: list[str] = Field(default_factory=list)
    verification: SolutionVerificationResult
    accepted: bool = False
    metadata: dict[str, str | int | float] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
