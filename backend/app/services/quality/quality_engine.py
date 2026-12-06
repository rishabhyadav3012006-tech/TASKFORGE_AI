"""Transparent Task Quality, Diversity, and Reliability Evaluation Engine (Phase 7)."""

from __future__ import annotations

import math
from collections import Counter, defaultdict

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.models.analysis import RepositoryAnalysisReport
from app.models.quality import (
    DiversityMetrics,
    QualityEvaluationReport,
    ReliabilityMetrics,
    TaskPairSimilarity,
    TaskQualityBreakdown,
)
from app.models.solutions import ReferenceSolution
from app.models.tasks import CodingTask
from app.models.tests import GeneratedTestSuite
from app.models.validation import ValidationResult

DUPLICATE_SIMILARITY_THRESHOLD = 0.75
CLARITY_KEYWORDS = (
    "return",
    "reject",
    "raise",
    "pass",
    "status",
    "error",
    "validate",
    "preserve",
    "display",
    "update",
    "400",
    "404",
    "422",
)


class QualityDiversityEngine:
    """Evaluates task diversity, per-task quality, and execution-backed reliability."""

    def evaluate(
        self,
        repository_name: str,
        tasks: list[CodingTask],
        analysis: RepositoryAnalysisReport | None = None,
        solutions: list[ReferenceSolution] | None = None,
        test_suites: list[GeneratedTestSuite] | None = None,
        validations: list[ValidationResult] | None = None,
    ) -> QualityEvaluationReport:
        """Compute transparent diversity, quality, and reliability metrics."""
        solutions_by_task = {s.task_id: s for s in (solutions or [])}
        suites_by_task = {ts.task_id: ts for ts in (test_suites or [])}
        validations_by_task: dict[str, list[ValidationResult]] = defaultdict(list)
        for val in validations or []:
            validations_by_task[val.task_id].append(val)

        diversity = self._compute_diversity(tasks)
        qualities = [
            self._compute_task_quality(
                task=t,
                analysis=analysis,
                solution=solutions_by_task.get(t.task_id),
                suite=suites_by_task.get(t.task_id),
                task_validations=validations_by_task.get(t.task_id, []),
            )
            for t in tasks
        ]
        avg_quality = (
            round(sum(q.overall_quality_score for q in qualities) / len(qualities), 2)
            if qualities
            else 0.0
        )
        reliability = self._compute_reliability(validations or [])

        return QualityEvaluationReport(
            repository_name=repository_name,
            total_tasks=len(tasks),
            diversity=diversity,
            task_qualities=qualities,
            average_quality_score=avg_quality,
            reliability=reliability,
        )

    def _compute_diversity(self, tasks: list[CodingTask]) -> DiversityMetrics:
        if not tasks:
            return DiversityMetrics(
                diversity_score=0.0,
                avg_semantic_similarity=0.0,
                max_semantic_similarity=0.0,
                duplicate_pairs=[],
                duplicate_count=0,
                unique_affected_files_count=0,
                file_variation_ratio=0.0,
                category_entropy_score=0.0,
                difficulty_spread_score=0.0,
                behavior_variation_score=0.0,
            )

        pair_sims: list[TaskPairSimilarity] = []
        if len(tasks) >= 2:
            docs = [
                f"{t.title} {t.problem_statement} {' '.join(t.functional_requirements)}"
                for t in tasks
            ]
            vectorizer = TfidfVectorizer(stop_words="english")
            matrix = vectorizer.fit_transform(docs)
            sim_matrix = cosine_similarity(matrix)

            for i in range(len(tasks)):
                for j in range(i + 1, len(tasks)):
                    score = round(float(max(0.0, min(1.0, sim_matrix[i, j]))), 4)
                    pair_sims.append(
                        TaskPairSimilarity(
                            task_a_id=tasks[i].task_id,
                            task_b_id=tasks[j].task_id,
                            similarity_score=score,
                            is_duplicate=score >= DUPLICATE_SIMILARITY_THRESHOLD,
                        )
                    )

        avg_sim = (
            round(sum(p.similarity_score for p in pair_sims) / len(pair_sims), 4)
            if pair_sims
            else 0.0
        )
        max_sim = max((p.similarity_score for p in pair_sims), default=0.0)
        dup_pairs = [p for p in pair_sims if p.is_duplicate]

        # File variation
        all_file_refs = [f for t in tasks for f in t.expected_modified_files]
        unique_files = set(all_file_refs)
        file_variation = (
            round(len(unique_files) / len(all_file_refs), 4) if all_file_refs else 0.0
        )

        # Category entropy (normalized to [0, 1])
        cat_counts = Counter(t.category for t in tasks)
        if len(cat_counts) <= 1:
            cat_entropy = 0.0
        else:
            total = len(tasks)
            raw_entropy = -sum(
                (c / total) * math.log2(c / total) for c in cat_counts.values()
            )
            max_entropy = math.log2(len(cat_counts))
            cat_entropy = round(raw_entropy / max_entropy, 4) if max_entropy > 0 else 0.0

        # Difficulty spread across {easy, medium, hard}
        diff_spread = round(len({t.difficulty for t in tasks}) / 3.0, 4)

        # Expected behavior variation
        behavior_sigs = {
            f"{t.category}|{'|'.join(t.functional_requirements[:2])}".lower()
            for t in tasks
        }
        behavior_variation = round(len(behavior_sigs) / len(tasks), 4)

        semantic_uniqueness = max(0.0, 1.0 - avg_sim)
        diversity_score = round(
            (
                0.35 * semantic_uniqueness
                + 0.20 * file_variation
                + 0.15 * cat_entropy
                + 0.15 * diff_spread
                + 0.15 * behavior_variation
            )
            * 100.0,
            2,
        )

        return DiversityMetrics(
            diversity_score=diversity_score,
            avg_semantic_similarity=avg_sim,
            max_semantic_similarity=max_sim,
            duplicate_pairs=dup_pairs,
            duplicate_count=len(dup_pairs),
            unique_affected_files_count=len(unique_files),
            file_variation_ratio=file_variation,
            category_entropy_score=cat_entropy,
            difficulty_spread_score=diff_spread,
            behavior_variation_score=behavior_variation,
        )

    def _compute_task_quality(
        self,
        task: CodingTask,
        analysis: RepositoryAnalysisReport | None,
        solution: ReferenceSolution | None,
        suite: GeneratedTestSuite | None,
        task_validations: list[ValidationResult],
    ) -> TaskQualityBreakdown:
        # 1. Requirement completeness
        checks = [
            bool(task.title.strip()),
            bool(task.problem_statement.strip()),
            bool(task.background_context.strip()),
            len(task.functional_requirements) >= 2,
            len(task.technical_requirements) >= 2,
            len(task.acceptance_criteria) >= 2,
            len(task.input_output_specs) >= 1,
            len(task.edge_cases) >= 2,
            len(task.constraints) >= 1,
            len(task.expected_modified_files) >= 1,
            len(task.testing_requirements) >= 2,
        ]
        req_completeness = round((sum(checks) / len(checks)) * 100.0, 2)

        # 2. Acceptance criteria clarity
        clear_count = sum(
            1
            for ac in task.acceptance_criteria
            if len(ac.split()) >= 4 and any(kw in ac.lower() for kw in CLARITY_KEYWORDS)
        )
        ac_clarity = (
            round((clear_count / len(task.acceptance_criteria)) * 100.0, 2)
            if task.acceptance_criteria
            else 0.0
        )

        # 3. Test coverage score
        test_coverage = (
            suite.coverage_report.requirement_coverage_pct if suite is not None else 0.0
        )

        # 4. Reference solution validity (strictly requires execution evidence for 100%)
        has_exec = len(task_validations) > 0
        if has_exec:
            passed_runs = sum(1 for v in task_validations if v.status == "Passed")
            sol_validity = round((passed_runs / len(task_validations)) * 100.0, 2)
        elif solution is not None and solution.accepted:
            sol_validity = 50.0  # Static compilation only; unexecuted
        else:
            sol_validity = 0.0

        # 5. Repository relevance
        if analysis is not None:
            known_files = {f.path for f in analysis.scan.files}
            matched = sum(
                1 for p in task.expected_modified_files if p.replace("\\", "/") in known_files
            )
            repo_relevance = round((matched / len(task.expected_modified_files)) * 100.0, 2)
        else:
            repo_relevance = 100.0 if task.expected_modified_files else 0.0

        # 6. Reproducibility score
        has_provenance = bool(task.model_name and task.prompt_version and task.seed is not None)
        if len(task_validations) >= 2:
            statuses = {v.status for v in task_validations}
            reproducibility = 100.0 if (has_provenance and len(statuses) == 1) else 50.0
        elif has_provenance and has_exec:
            reproducibility = 75.0
        elif has_provenance:
            reproducibility = 40.0
        else:
            reproducibility = 0.0

        overall = round(
            (
                req_completeness
                + ac_clarity
                + test_coverage
                + sol_validity
                + repo_relevance
                + reproducibility
            )
            / 6.0,
            2,
        )

        return TaskQualityBreakdown(
            task_id=task.task_id,
            requirement_completeness=req_completeness,
            acceptance_criteria_clarity=ac_clarity,
            test_coverage_score=test_coverage,
            reference_solution_validity=sol_validity,
            repository_relevance=repo_relevance,
            reproducibility_score=reproducibility,
            overall_quality_score=overall,
            has_execution_evidence=has_exec,
        )

    def _compute_reliability(
        self, validations: list[ValidationResult]
    ) -> ReliabilityMetrics:
        if not validations:
            return ReliabilityMetrics(
                reliability_score=0.0,
                has_execution_evidence=False,
                reference_pass_rate_pct=0.0,
                test_execution_consistency_pct=0.0,
                repeated_execution_match_pct=0.0,
                build_success_rate_pct=0.0,
                regression_pass_rate_pct=0.0,
                total_executions=0,
            )

        total = len(validations)
        passed = sum(1 for v in validations if v.status == "Passed")
        builds_ok = sum(1 for v in validations if v.build_passed)

        ref_pass_rate = round((passed / total) * 100.0, 2)
        build_rate = round((builds_ok / total) * 100.0, 2)
        regression_rate = round(
            sum(v.test_summary.pass_rate_pct for v in validations) / total, 2
        )

        # Consistency across repeated executions per task
        by_task: dict[str, list[ValidationResult]] = defaultdict(list)
        for v in validations:
            by_task[v.task_id].append(v)

        repeated_groups = [runs for runs in by_task.values() if len(runs) >= 2]
        if repeated_groups:
            consistent_groups = sum(
                1
                for runs in repeated_groups
                if len({(r.status, r.test_summary.passed, r.test_summary.failed) for r in runs})
                == 1
            )
            repeated_match = round((consistent_groups / len(repeated_groups)) * 100.0, 2)
            consistency_pct = repeated_match
        else:
            repeated_match = 0.0
            consistency_pct = ref_pass_rate

        reliability_score = round(
            0.35 * ref_pass_rate
            + 0.25 * build_rate
            + 0.20 * regression_rate
            + 0.20 * consistency_pct,
            2,
        )

        return ReliabilityMetrics(
            reliability_score=reliability_score,
            has_execution_evidence=True,
            reference_pass_rate_pct=ref_pass_rate,
            test_execution_consistency_pct=consistency_pct,
            repeated_execution_match_pct=repeated_match,
            build_success_rate_pct=build_rate,
            regression_pass_rate_pct=regression_rate,
            total_executions=total,
        )
