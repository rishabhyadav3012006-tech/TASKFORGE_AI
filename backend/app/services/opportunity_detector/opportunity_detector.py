"""Phase 2 Intelligent Coding Opportunity Detection orchestrator."""

from __future__ import annotations

import hashlib
from collections import Counter
from pathlib import Path

from app.models.analysis import RepositoryAnalysisReport
from app.models.opportunities import (
    CodingOpportunity,
    EstimatedComplexity,
    OpportunityDetectionReport,
)
from app.services.analyzer import RepositoryAnalyzer
from app.services.opportunity_detector.js_pattern_analyzer import (
    analyze_js_file,
    extract_js_functions,
)
from app.services.opportunity_detector.python_ast_analyzer import (
    FunctionFingerprint,
    RawOpportunity,
    analyze_python_file,
    detect_repeated_python_patterns,
    extract_python_functions,
)


class OpportunityDetector:
    """Identifies repository-grounded coding task opportunities from Phase 1 analysis and source ASTs."""

    def __init__(self, repository_analyzer: RepositoryAnalyzer | None = None) -> None:
        self.repository_analyzer = repository_analyzer or RepositoryAnalyzer()

    def detect_from_path(self, repo_path: str | Path) -> OpportunityDetectionReport:
        """Run Phase 1 analysis on `repo_path` and detect Phase 2 coding opportunities."""
        analysis = self.repository_analyzer.analyze(repo_path)
        return self.detect(analysis)

    def detect(self, analysis: RepositoryAnalysisReport) -> OpportunityDetectionReport:
        """Analyze source files and architecture map to produce ranked coding opportunities."""
        root = Path(analysis.root_path)
        raw_findings: list[RawOpportunity] = []
        fingerprints: list[FunctionFingerprint] = []
        functions_by_file: dict[str, list[str]] = {}

        for scanned in analysis.scan.files:
            if scanned.role != "source":
                continue
            full_path = root / scanned.path
            content = self._safe_read(full_path)
            if content is None:
                continue

            if scanned.language == "Python":
                functions_by_file[scanned.path] = extract_python_functions(content)
                raw_findings.extend(analyze_python_file(scanned.path, content, fingerprints))
            elif scanned.language in {"TypeScript", "JavaScript"}:
                functions_by_file[scanned.path] = extract_js_functions(content)
                raw_findings.extend(analyze_js_file(scanned.path, content))

        # Cross-file repeated AST pattern detection
        raw_findings.extend(detect_repeated_python_patterns(fingerprints))

        # Architectural missing functionality & missing test coverage
        raw_findings.extend(self._detect_missing_functionality(analysis))
        raw_findings.extend(self._detect_missing_tests(analysis, functions_by_file))

        opportunities = self._finalize_opportunities(raw_findings)
        category_counts = dict(Counter(op.category for op in opportunities))
        difficulty_counts = dict(Counter(op.difficulty for op in opportunities))

        return OpportunityDetectionReport(
            repository_name=analysis.repository_name,
            root_path=analysis.root_path,
            total_opportunities=len(opportunities),
            category_breakdown=category_counts,
            difficulty_breakdown=difficulty_counts,
            opportunities=opportunities,
        )

    def _detect_missing_functionality(
        self, analysis: RepositoryAnalysisReport
    ) -> list[RawOpportunity]:
        findings: list[RawOpportunity] = []
        arch = analysis.architecture
        endpoint_paths = " ".join(ep.path.lower() for ep in arch.api_endpoints)

        for model in arch.database_models:
            if model.kind not in {"orm_model", "prisma_model"}:
                continue
            slug = (model.table_name or model.name).lower()
            if slug not in endpoint_paths and f"{slug}s" not in endpoint_paths:
                field_list = ", ".join(f.name for f in model.fields[:5])
                findings.append(
                    RawOpportunity(
                        title=f"Implement CRUD API endpoints for `{model.name}`",
                        description=(
                            f"Database model `{model.name}` in `{model.file_path}:{model.line_number}` "
                            f"(fields: {field_list or 'none detected'}) has no corresponding REST endpoints."
                        ),
                        category="missing_functionality",
                        difficulty="medium",
                        affected_files=[model.file_path],
                        relevant_functions=[model.name],
                        expected_behavior=(
                            f"Expose create, read, update, and delete endpoints for `{model.name}` "
                            "with request/response schema validation and proper HTTP status codes."
                        ),
                        complexity_score=6,
                        estimated_minutes=60,
                        complexity_rationale="Requires routing, validation schemas, and persistence wiring.",
                        evidence=[f"{model.file_path}:{model.line_number}: model `{model.name}` unexposed"],
                        relevance_score=0.92,
                    )
                )

        if arch.api_endpoints and not any(
            ep.method in {"PUT", "PATCH", "DELETE"} for ep in arch.api_endpoints
        ):
            sample_ep = arch.api_endpoints[0]
            findings.append(
                RawOpportunity(
                    title="Add update and delete lifecycle endpoints for existing resources",
                    description=(
                        f"The API currently exposes {len(arch.api_endpoints)} endpoint(s) "
                        "(GET/POST only) without resource update (PATCH/PUT) or deletion (DELETE) routes."
                    ),
                    category="missing_functionality",
                    difficulty="medium",
                    affected_files=[sample_ep.file_path],
                    relevant_functions=[ep.handler for ep in arch.api_endpoints[:4]],
                    expected_behavior=(
                        "Add PATCH/DELETE endpoints for existing resources, returning 404 when a "
                        "resource ID does not exist and validating partial updates."
                    ),
                    complexity_score=5,
                    estimated_minutes=45,
                    complexity_rationale="Extends existing router/controller patterns with update/delete handlers.",
                    evidence=[f"Detected methods: {sorted({ep.method for ep in arch.api_endpoints})}"],
                    relevance_score=0.83,
                )
            )

        return findings

    def _detect_missing_tests(
        self,
        analysis: RepositoryAnalysisReport,
        functions_by_file: dict[str, list[str]],
    ) -> list[RawOpportunity]:
        findings: list[RawOpportunity] = []
        for mod_path in analysis.architecture.tests.untested_source_modules:
            funcs = functions_by_file.get(mod_path, [])
            if not funcs:
                continue
            findings.append(
                RawOpportunity(
                    title=f"Add automated unit tests for `{mod_path}`",
                    description=(
                        f"Source module `{mod_path}` defines {len(funcs)} function(s) "
                        f"({', '.join(funcs[:4])}) but has no matching test file."
                    ),
                    category="missing_test_coverage",
                    difficulty="easy",
                    affected_files=[mod_path],
                    relevant_functions=funcs[:6],
                    expected_behavior=(
                        f"Create an automated test suite covering happy-path, boundary, and error "
                        f"cases for `{mod_path}`."
                    ),
                    complexity_score=3,
                    estimated_minutes=30,
                    complexity_rationale=f"Covers {len(funcs)} existing function(s) without modifying production logic.",
                    evidence=[f"Untested module `{mod_path}` with functions: {', '.join(funcs[:5])}"],
                    relevance_score=0.82,
                )
            )
        return findings

    def _finalize_opportunities(
        self, raw_findings: list[RawOpportunity]
    ) -> list[CodingOpportunity]:
        seen_keys: set[tuple[str, str, str]] = set()
        opportunities: list[CodingOpportunity] = []

        for raw in raw_findings:
            primary_file = raw.affected_files[0]
            primary_sym = raw.relevant_functions[0] if raw.relevant_functions else raw.title[:40]
            dedup_key = (raw.category, primary_file, primary_sym)
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            raw_id = f"{raw.category}|{','.join(sorted(raw.affected_files))}|{primary_sym}|{raw.title}"
            opp_id = f"opp_{hashlib.sha256(raw_id.encode('utf-8')).hexdigest()[:10]}"

            label = (
                "low"
                if raw.complexity_score <= 3
                else ("medium" if raw.complexity_score <= 6 else "high")
            )

            opportunities.append(
                CodingOpportunity(
                    opportunity_id=opp_id,
                    title=raw.title,
                    description=raw.description,
                    category=raw.category,  # type: ignore[arg-type]
                    difficulty=raw.difficulty,  # type: ignore[arg-type]
                    affected_files=raw.affected_files,
                    relevant_functions=raw.relevant_functions,
                    expected_behavior=raw.expected_behavior,
                    estimated_complexity=EstimatedComplexity(
                        score=raw.complexity_score,
                        label=label,  # type: ignore[arg-type]
                        estimated_minutes=raw.estimated_minutes,
                        rationale=raw.complexity_rationale,
                    ),
                    evidence=raw.evidence,
                    relevance_score=round(raw.relevance_score, 3),
                )
            )

        opportunities.sort(
            key=lambda op: (-op.relevance_score, -op.estimated_complexity.score, op.opportunity_id)
        )
        return opportunities

    def _safe_read(self, path: Path) -> str | None:
        try:
            return path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return None
