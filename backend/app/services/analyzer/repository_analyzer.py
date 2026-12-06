"""Main orchestrator for Phase 1 Repository Inspection & Project Architecture."""

from __future__ import annotations

import subprocess
from pathlib import Path

from app.models.analysis import GitMetadata, RepositoryAnalysisReport
from app.services.analyzer.architecture_mapper import ArchitectureMapper
from app.services.analyzer.dependency_analyzer import DependencyAnalyzer
from app.services.analyzer.file_scanner import FileScanner
from app.services.analyzer.report_generator import CodebaseReportGenerator


class RepositoryAnalyzer:
    """Analyzes an existing repository in read-only mode and produces a structured report."""

    def __init__(
        self,
        file_scanner: FileScanner | None = None,
        dependency_analyzer: DependencyAnalyzer | None = None,
        architecture_mapper: ArchitectureMapper | None = None,
        report_generator: CodebaseReportGenerator | None = None,
    ) -> None:
        self.file_scanner = file_scanner or FileScanner()
        self.dependency_analyzer = dependency_analyzer or DependencyAnalyzer()
        self.architecture_mapper = architecture_mapper or ArchitectureMapper()
        self.report_generator = report_generator or CodebaseReportGenerator()

    def analyze(self, repo_path: str | Path) -> RepositoryAnalysisReport:
        """Inspect `repo_path` without modifying it and return a complete analysis report."""
        root = Path(repo_path).resolve()
        if not root.exists() or not root.is_dir():
            raise ValueError(f"Invalid repository directory: {root}")

        repo_name = root.name
        git_meta = self._read_git_metadata(root)
        scan = self.file_scanner.scan(root)
        dependencies = self.dependency_analyzer.analyze(root, scan.files)
        architecture = self.architecture_mapper.map_architecture(root, scan.files)
        report = self.report_generator.generate(
            repository_name=repo_name,
            scan=scan,
            dependencies=dependencies,
            architecture=architecture,
        )

        return RepositoryAnalysisReport(
            repository_name=repo_name,
            root_path=str(root),
            git=git_meta,
            scan=scan,
            dependencies=dependencies,
            architecture=architecture,
            report=report,
        )

    def _read_git_metadata(self, root: Path) -> GitMetadata:
        git_dir = root / ".git"
        if not git_dir.exists():
            return GitMetadata(is_git_repo=False)

        branch = self._run_git_readonly(root, ["rev-parse", "--abbrev-ref", "HEAD"])
        commit_hash = self._run_git_readonly(root, ["rev-parse", "--short", "HEAD"])
        return GitMetadata(
            is_git_repo=True,
            branch=branch,
            commit_hash=commit_hash,
        )

    def _run_git_readonly(self, root: Path, args: list[str]) -> str | None:
        try:
            proc = subprocess.run(
                ["git", "-C", str(root), *args],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if proc.returncode == 0:
                val = proc.stdout.strip()
                return val or None
        except (OSError, subprocess.SubprocessError):
            pass
        return None
