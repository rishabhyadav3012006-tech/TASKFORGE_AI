"""Structured completeness and contradiction validator for generated CodingTasks."""

from __future__ import annotations

from pathlib import Path

from app.models.analysis import RepositoryAnalysisReport
from app.models.tasks import CodingTask


class TaskValidator:
    """Rejects incomplete, repository-irrelevant, or contradictory coding tasks."""

    def validate(
        self,
        task: CodingTask,
        analysis: RepositoryAnalysisReport,
        seen_titles: set[str] | None = None,
    ) -> tuple[bool, list[str]]:
        """Validate `task` against `analysis` and return `(is_valid, rejection_reasons)`."""
        reasons: list[str] = []

        # 1. Duplicate title check
        norm_title = task.title.strip().lower()
        if seen_titles is not None and norm_title in seen_titles:
            reasons.append(f"Duplicate task title: '{task.title}'")

        # 2. Completeness checks
        if len(task.functional_requirements) < 2:
            reasons.append("Insufficient functional requirements (minimum 2).")
        if len(task.technical_requirements) < 2:
            reasons.append("Insufficient technical requirements (minimum 2).")
        if len(task.acceptance_criteria) < 2:
            reasons.append("Insufficient acceptance criteria (minimum 2).")
        if len(task.edge_cases) < 2:
            reasons.append("Insufficient edge cases (minimum 2).")
        if len(task.testing_requirements) < 2:
            reasons.append("Insufficient testing requirements (minimum 2).")

        # 3. Difficulty vs estimated completion time consistency
        mins = task.estimated_completion_minutes
        if task.difficulty == "easy" and mins > 90:
            reasons.append(
                f"Contradictory difficulty/time: 'easy' task estimates {mins} minutes (max 90)."
            )
        elif task.difficulty == "medium" and (mins < 20 or mins > 180):
            reasons.append(
                f"Contradictory difficulty/time: 'medium' task estimates {mins} minutes (expected 20-180)."
            )
        elif task.difficulty == "hard" and mins < 60:
            reasons.append(
                f"Contradictory difficulty/time: 'hard' task estimates {mins} minutes (min 60)."
            )

        # 4. Repository file relevance
        known_files = {f.path for f in analysis.scan.files}
        known_dirs = {str(Path(f.path).parent).replace("\\", "/") for f in analysis.scan.files}
        known_dirs.add(".")
        known_dirs.add("tests")

        for mod_path in task.expected_modified_files:
            norm_path = mod_path.replace("\\", "/").lstrip("./")
            parent_dir = str(Path(norm_path).parent).replace("\\", "/")
            fname = Path(norm_path).name.lower()
            is_new_test_file = (
                fname.startswith("test_")
                or fname.endswith("_test.py")
                or ".test." in fname
                or ".spec." in fname
            )
            if norm_path not in known_files and not (is_new_test_file and parent_dir in known_dirs):
                reasons.append(
                    f"Expected modified file '{mod_path}' does not exist in repository."
                )

        # 5. Category vs file type consistency
        if task.category == "frontend_development":
            has_frontend_file = any(
                p.endswith((".ts", ".tsx", ".js", ".jsx", ".css", ".scss", ".html"))
                or "frontend" in p.lower()
                for p in task.expected_modified_files
            )
            if not has_frontend_file:
                reasons.append(
                    "Contradiction: 'frontend_development' task has no frontend files in expected_modified_files."
                )

        if task.category in {"backend_development", "api_development", "database_modifications"}:
            only_docs_or_styles = all(
                p.endswith((".md", ".txt", ".css", ".scss")) for p in task.expected_modified_files
            )
            if only_docs_or_styles:
                reasons.append(
                    f"Contradiction: '{task.category}' task only references documentation/style files."
                )

        return (len(reasons) == 0, reasons)
