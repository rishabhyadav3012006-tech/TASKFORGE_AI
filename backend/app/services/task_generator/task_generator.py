"""Phase 3 AI Coding Task Generator engine."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from app.models.analysis import RepositoryAnalysisReport
from app.models.opportunities import CodingOpportunity, OpportunityDetectionReport
from app.models.tasks import (
    CodingTask,
    DifficultyLevel,
    InputOutputSpec,
    RejectedTaskRecord,
    TaskCategory,
    TaskGenerationResult,
)
from app.services.analyzer import RepositoryAnalyzer
from app.services.llm.client import LLMClient
from app.services.llm.prompts import (
    TASK_GENERATION_PROMPT_VERSION,
    TASK_GENERATION_SYSTEM_PROMPT,
    build_task_generation_prompt,
)
from app.services.opportunity_detector import OpportunityDetector
from app.services.task_generator.task_validator import TaskValidator

OPPORTUNITY_TO_TASK_CATEGORY: dict[str, TaskCategory] = {
    "missing_functionality": "feature_development",
    "incomplete_implementation": "backend_development",
    "potential_improvement": "refactoring",
    "repeated_pattern": "refactoring",
    "error_handling_gap": "bug_fixing",
    "missing_validation": "security_improvements",
    "performance_opportunity": "performance_optimization",
    "missing_test_coverage": "backend_development",
}


class TaskGenerator:
    """Generates validated, repository-grounded CodingTasks across categories and difficulties."""

    def __init__(
        self,
        repository_analyzer: RepositoryAnalyzer | None = None,
        opportunity_detector: OpportunityDetector | None = None,
        llm_client: LLMClient | None = None,
        validator: TaskValidator | None = None,
    ) -> None:
        self.repository_analyzer = repository_analyzer or RepositoryAnalyzer()
        self.opportunity_detector = opportunity_detector or OpportunityDetector(
            self.repository_analyzer
        )
        self.llm_client = llm_client or LLMClient()
        self.validator = validator or TaskValidator()

    def generate_from_path(
        self,
        repo_path: str | Path,
        count: int = 3,
        difficulties: list[DifficultyLevel] | None = None,
        categories: list[TaskCategory] | None = None,
    ) -> TaskGenerationResult:
        """Analyze `repo_path`, detect opportunities, and generate validated tasks."""
        analysis = self.repository_analyzer.analyze(repo_path)
        opp_report = self.opportunity_detector.detect(analysis)
        return self.generate(
            analysis=analysis,
            opportunity_report=opp_report,
            count=count,
            difficulties=difficulties,
            categories=categories,
        )

    def generate(
        self,
        analysis: RepositoryAnalysisReport,
        opportunity_report: OpportunityDetectionReport,
        count: int = 3,
        difficulties: list[DifficultyLevel] | None = None,
        categories: list[TaskCategory] | None = None,
    ) -> TaskGenerationResult:
        """Generate `count` validated CodingTasks from Phase 1 & Phase 2 reports."""
        selected_pairs = self._select_opportunities(
            opportunities=opportunity_report.opportunities,
            analysis=analysis,
            count=count,
            target_difficulties=difficulties,
            target_categories=categories,
        )

        tasks: list[CodingTask] = []
        rejected: list[RejectedTaskRecord] = []
        seen_titles: set[str] = set()

        for opp, task_category, difficulty in selected_pairs:
            candidate = self._build_single_task(
                analysis=analysis,
                opp=opp,
                task_category=task_category,
                difficulty=difficulty,
            )
            is_valid, reasons = self.validator.validate(
                candidate, analysis, seen_titles=seen_titles
            )
            if is_valid:
                seen_titles.add(candidate.title.strip().lower())
                tasks.append(candidate)
            else:
                rejected.append(RejectedTaskRecord(task_title=candidate.title, reasons=reasons))

        return TaskGenerationResult(
            repository_name=analysis.repository_name,
            root_path=analysis.root_path,
            total_generated=len(tasks),
            total_rejected=len(rejected),
            tasks=tasks,
            rejected_tasks=rejected,
            generation_metadata={
                "provider": self.llm_client.resolve_provider(),
                "model": self.llm_client.settings.llm_model,
                "prompt_version": TASK_GENERATION_PROMPT_VERSION,
                "seed": self.llm_client.settings.llm_seed,
            },
        )

    def _select_opportunities(
        self,
        opportunities: list[CodingOpportunity],
        analysis: RepositoryAnalysisReport,
        count: int,
        target_difficulties: list[DifficultyLevel] | None,
        target_categories: list[TaskCategory] | None,
    ) -> list[tuple[CodingOpportunity, TaskCategory, DifficultyLevel]]:
        if not opportunities:
            return []

        diff_cycle: list[DifficultyLevel] = target_difficulties or ["easy", "medium", "hard"]
        selected: list[tuple[CodingOpportunity, TaskCategory, DifficultyLevel]] = []
        used_opp_ids: set[str] = set()

        for idx in range(count):
            desired_diff = diff_cycle[idx % len(diff_cycle)]
            desired_cat = target_categories[idx % len(target_categories)] if target_categories else None

            chosen: CodingOpportunity | None = None
            for opp in opportunities:
                if opp.opportunity_id in used_opp_ids:
                    continue
                mapped_cat = self._map_category(opp, analysis)
                if desired_cat and mapped_cat != desired_cat:
                    continue
                if opp.difficulty == desired_diff:
                    chosen = opp
                    break

            if chosen is None:
                for opp in opportunities:
                    if opp.opportunity_id in used_opp_ids:
                        continue
                    mapped_cat = self._map_category(opp, analysis)
                    if desired_cat and mapped_cat != desired_cat:
                        continue
                    chosen = opp
                    break

            if chosen is None:
                chosen = opportunities[idx % len(opportunities)]

            used_opp_ids.add(chosen.opportunity_id)
            final_cat = desired_cat or self._map_category(chosen, analysis)
            final_diff: DifficultyLevel = (
                desired_diff if target_difficulties else chosen.difficulty
            )
            selected.append((chosen, final_cat, final_diff))

        return selected

    def _map_category(
        self, opp: CodingOpportunity, analysis: RepositoryAnalysisReport
    ) -> TaskCategory:
        primary_file = opp.affected_files[0].lower()
        if any(
            primary_file.endswith(ext) for ext in (".tsx", ".jsx", ".css", ".scss", ".html")
        ) and "/api/" not in primary_file:
            return "frontend_development"
        if any(m.file_path.lower() == primary_file for m in analysis.architecture.database_models):
            if opp.category == "missing_functionality":
                return "api_development"
            return "database_modifications"
        if (
            any(ep.file_path.lower() == primary_file for ep in analysis.architecture.api_endpoints)
            and opp.category == "missing_functionality"
        ):
            return "api_development"
        return OPPORTUNITY_TO_TASK_CATEGORY.get(opp.category, "feature_development")

    def _build_single_task(
        self,
        analysis: RepositoryAnalysisReport,
        opp: CodingOpportunity,
        task_category: TaskCategory,
        difficulty: DifficultyLevel,
    ) -> CodingTask:
        code_context = self._read_code_context(analysis.root_path, opp.affected_files)
        user_prompt = build_task_generation_prompt(
            repository_name=analysis.repository_name,
            architecture_style=analysis.report.architecture_style,
            frameworks=analysis.report.detected_frameworks,
            opportunity_title=opp.title,
            opportunity_description=opp.description,
            category=task_category,
            difficulty=difficulty,
            affected_files=opp.affected_files,
            relevant_functions=opp.relevant_functions,
            expected_behavior=opp.expected_behavior,
            code_context=code_context,
        )

        llm_resp = self.llm_client.generate_json(
            system_prompt=TASK_GENERATION_SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )

        task_id = self._deterministic_task_id(opp.opportunity_id, task_category, difficulty)

        if llm_resp.parsed_json is not None and not llm_resp.used_fallback:
            task = self._parse_llm_task(
                task_id=task_id,
                data=llm_resp.parsed_json,
                opp=opp,
                task_category=task_category,
                difficulty=difficulty,
                model_name=llm_resp.model,
            )
            if task is not None:
                return task

        return self._synthesize_deterministic_task(
            task_id=task_id,
            analysis=analysis,
            opp=opp,
            task_category=task_category,
            difficulty=difficulty,
        )

    def _parse_llm_task(
        self,
        task_id: str,
        data: dict[str, Any],
        opp: CodingOpportunity,
        task_category: TaskCategory,
        difficulty: DifficultyLevel,
        model_name: str,
    ) -> CodingTask | None:
        try:
            return CodingTask(
                task_id=task_id,
                title=str(data["title"]),
                problem_statement=str(data["problem_statement"]),
                background_context=str(data["background_context"]),
                functional_requirements=[str(x) for x in data["functional_requirements"]],
                technical_requirements=[str(x) for x in data["technical_requirements"]],
                acceptance_criteria=[str(x) for x in data["acceptance_criteria"]],
                input_output_specs=[
                    InputOutputSpec(**spec) for spec in data["input_output_specs"]
                ],
                edge_cases=[str(x) for x in data["edge_cases"]],
                constraints=[str(x) for x in data["constraints"]],
                expected_modified_files=[str(x) for x in data["expected_modified_files"]],
                category=task_category,
                difficulty=difficulty,
                estimated_completion_minutes=int(data["estimated_completion_minutes"]),
                testing_requirements=[str(x) for x in data["testing_requirements"]],
                source_opportunity_id=opp.opportunity_id,
                generation_mode="llm",
                model_name=model_name,
                prompt_version=TASK_GENERATION_PROMPT_VERSION,
                seed=self.llm_client.settings.llm_seed,
            )
        except (KeyError, TypeError, ValueError):
            return None

    def _synthesize_deterministic_task(
        self,
        task_id: str,
        analysis: RepositoryAnalysisReport,
        opp: CodingOpportunity,
        task_category: TaskCategory,
        difficulty: DifficultyLevel,
    ) -> CodingTask:
        mins_by_diff = {"easy": 35, "medium": 75, "hard": 135}
        estimated_mins = max(
            15,
            min(240, opp.estimated_complexity.estimated_minutes),
        )
        if difficulty == "easy" and estimated_mins > 90:
            estimated_mins = mins_by_diff["easy"]
        elif difficulty == "medium" and (estimated_mins < 20 or estimated_mins > 180):
            estimated_mins = mins_by_diff["medium"]
        elif difficulty == "hard" and estimated_mins < 60:
            estimated_mins = mins_by_diff["hard"]

        affected = list(opp.affected_files)
        funcs_str = ", ".join(opp.relevant_functions) if opp.relevant_functions else "target module"
        frameworks_str = ", ".join(analysis.report.detected_frameworks) or "the existing stack"

        return CodingTask(
            task_id=task_id,
            title=opp.title,
            problem_statement=(
                f"{opp.description} Currently, `{', '.join(affected)}` lacks the required "
                f"implementation or safeguards for `{funcs_str}`."
            ),
            background_context=(
                f"In `{analysis.repository_name}` ({analysis.report.architecture_style} using "
                f"{frameworks_str}), static and architectural inspection identified this gap: "
                f"{'; '.join(opp.evidence) or opp.title}."
            ),
            functional_requirements=[
                opp.expected_behavior,
                f"Integrate cleanly with existing symbols ({funcs_str}) in `{affected[0]}`.",
                "Preserve all existing public interfaces and passing behavior.",
            ],
            technical_requirements=[
                f"Follow the conventions and frameworks already used in `{analysis.repository_name}` ({frameworks_str}).",
                f"Keep changes scoped to `{', '.join(affected)}` and corresponding test files.",
                "Handle invalid inputs and failure states explicitly without silent exception swallowing.",
            ],
            acceptance_criteria=[
                f"All functional requirements for `{opp.title}` are implemented in `{affected[0]}`.",
                "Existing automated tests continue to pass without regressions.",
                "New automated tests cover happy-path, boundary, and error scenarios and pass.",
            ],
            input_output_specs=[
                InputOutputSpec(
                    input_description=f"Valid and invalid inputs passed to `{funcs_str}` in `{affected[0]}`.",
                    output_description="Expected structured return value or explicit validation/error response.",
                    example_input=f"Valid invocation of `{funcs_str}` with repository-typed payload",
                    example_output="Expected domain result or structured 4xx/ValueError on invalid input",
                )
            ],
            edge_cases=[
                "Empty, null, or missing required input fields.",
                "Boundary values (zero, negative numbers, or empty collections).",
                "Unexpected internal/dependency error handled without crashing or silent failure.",
            ],
            constraints=[
                "Do not break existing API contracts or database schemas.",
                "Avoid introducing unnecessary third-party dependencies.",
            ],
            expected_modified_files=affected,
            category=task_category,
            difficulty=difficulty,
            estimated_completion_minutes=estimated_mins,
            testing_requirements=[
                f"Unit/integration tests verifying `{funcs_str}` happy-path behavior.",
                "Negative and boundary tests verifying error handling and input validation.",
            ],
            source_opportunity_id=opp.opportunity_id,
            generation_mode="deterministic_local",
            model_name="deterministic-ast-v1",
            prompt_version=TASK_GENERATION_PROMPT_VERSION,
            seed=self.llm_client.settings.llm_seed,
        )

    def _read_code_context(self, root_path: str, files: list[str]) -> str:
        root = Path(root_path)
        snippets: list[str] = []
        for rel in files[:3]:
            full = root / rel
            if not full.is_file():
                continue
            try:
                text = full.read_text(encoding="utf-8", errors="ignore")
                snippets.append(f"--- {rel} ---\n{text[:1500]}")
            except OSError:
                continue
        return "\n\n".join(snippets)

    def _deterministic_task_id(
        self, opp_id: str, category: str, difficulty: str
    ) -> str:
        raw = f"{opp_id}|{category}|{difficulty}"
        return f"task_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:10]}"
