"""Generates structured architecture reports and preliminary coding-task opportunities."""

from __future__ import annotations

from app.models.analysis import (
    ArchitectureMap,
    CodebaseReport,
    DependencyReport,
    ScanResult,
    TaskOpportunitySeed,
)


class CodebaseReportGenerator:
    """Builds a structured CodebaseReport and Markdown summary from analysis artifacts."""

    def generate(
        self,
        repository_name: str,
        scan: ScanResult,
        dependencies: DependencyReport,
        architecture: ArchitectureMap,
    ) -> CodebaseReport:
        primary_languages = [
            lang.language
            for lang in scan.languages
            if lang.language not in {"JSON", "YAML", "TOML", "Markdown", "Text", "Git", "Env"}
        ][:5]
        detected_frameworks = [fw.name for fw in dependencies.frameworks]
        architecture_style = self._infer_architecture_style(
            detected_frameworks, architecture
        )
        entry_points_summary = [
            f"[{ep.kind}] {ep.path} ({ep.framework or 'generic'})"
            for ep in architecture.entry_points
        ]

        test_status = self._describe_test_status(architecture)
        opportunities = self._build_opportunities(architecture)

        summary = (
            f"{repository_name} is a {architecture_style} repository containing "
            f"{scan.total_files} files ({scan.total_lines} lines) across "
            f"{', '.join(primary_languages) or 'detected languages'}. "
            f"Detected {len(architecture.api_endpoints)} API endpoint(s), "
            f"{len(architecture.database_models)} data model(s)/schema(s), and "
            f"{architecture.tests.total_test_cases} automated test case(s)."
        )

        markdown_report = self._render_markdown(
            repository_name=repository_name,
            summary=summary,
            architecture_style=architecture_style,
            scan=scan,
            dependencies=dependencies,
            architecture=architecture,
            test_status=test_status,
            opportunities=opportunities,
        )

        return CodebaseReport(
            repository_name=repository_name,
            summary=summary,
            architecture_style=architecture_style,
            primary_languages=primary_languages,
            detected_frameworks=detected_frameworks,
            entry_points_summary=entry_points_summary,
            api_surface_count=len(architecture.api_endpoints),
            data_model_count=len(architecture.database_models),
            test_coverage_status=test_status,
            task_opportunities=opportunities,
            markdown_report=markdown_report,
        )

    def _infer_architecture_style(
        self, frameworks: list[str], architecture: ArchitectureMap
    ) -> str:
        fw_set = {f.lower() for f in frameworks}
        has_frontend = any(ep.kind == "frontend" for ep in architecture.entry_points) or bool(
            fw_set & {"next.js", "react", "vite"}
        )
        has_backend = any(ep.kind == "backend" for ep in architecture.entry_points) or bool(
            fw_set & {"fastapi", "django", "flask", "express", "nestjs"}
        )

        if has_frontend and has_backend:
            return "Full-Stack Web Application"
        if "fastapi" in fw_set:
            return "Python REST API (FastAPI)"
        if "flask" in fw_set:
            return "Python Web / API (Flask)"
        if "django" in fw_set:
            return "Python Web Application (Django)"
        if "next.js" in fw_set:
            return "Full-Stack / Frontend (Next.js)"
        if "express" in fw_set or "nestjs" in fw_set:
            return "Node.js Backend API"
        if has_frontend:
            return "Frontend Application"
        if has_backend:
            return "Backend Service"
        return "Modular Software Project"

    def _describe_test_status(self, architecture: ArchitectureMap) -> str:
        tests = architecture.tests
        if tests.total_test_cases == 0:
            return "No automated test cases detected"
        untested_count = len(tests.untested_source_modules)
        return (
            f"{tests.total_test_cases} test case(s) across {tests.total_test_files} file(s); "
            f"{untested_count} source module(s) without matching tests"
        )

    def _build_opportunities(
        self, architecture: ArchitectureMap
    ) -> list[TaskOpportunitySeed]:
        opportunities: list[TaskOpportunitySeed] = []

        for ext in architecture.extension_points:
            difficulty = "easy" if ext.category in {"missing_tests", "todo_marker"} else "medium"
            opportunities.append(
                TaskOpportunitySeed(
                    title=ext.title,
                    category=ext.category,
                    rationale=ext.description,
                    affected_files=[ext.file_path],
                    suggested_difficulty=difficulty,
                )
            )

        if architecture.api_endpoints and not any(
            ep.method in {"DELETE", "PATCH"} for ep in architecture.api_endpoints
        ):
            sample_file = architecture.api_endpoints[0].file_path
            opportunities.append(
                TaskOpportunitySeed(
                    title="Add update/delete lifecycle endpoints with validation",
                    category="api_development",
                    rationale=(
                        "Existing API surface exposes read/create routes without PATCH/DELETE "
                        "lifecycle operations."
                    ),
                    affected_files=[sample_file],
                    suggested_difficulty="medium",
                )
            )

        return opportunities

    def _render_markdown(
        self,
        repository_name: str,
        summary: str,
        architecture_style: str,
        scan: ScanResult,
        dependencies: DependencyReport,
        architecture: ArchitectureMap,
        test_status: str,
        opportunities: list[TaskOpportunitySeed],
    ) -> str:
        lines: list[str] = [
            f"# Repository Architecture Report: {repository_name}",
            "",
            f"**Architecture Style:** {architecture_style}",
            "",
            "## Executive Summary",
            summary,
            "",
            "## Language Breakdown",
        ]

        if scan.languages:
            for lang in scan.languages:
                lines.append(
                    f"- **{lang.language}**: {lang.file_count} file(s), "
                    f"{lang.line_count} line(s) ({lang.percentage}%)"
                )
        else:
            lines.append("- No recognized source languages detected.")

        lines.extend(["", "## Detected Frameworks & Tooling"])
        if dependencies.frameworks:
            for fw in dependencies.frameworks:
                lines.append(f"- **{fw.name}** ({fw.category}) — {fw.evidence}")
        else:
            lines.append("- None detected.")

        lines.extend(["", "## Entry Points"])
        if architecture.entry_points:
            for ep in architecture.entry_points:
                lines.append(f"- `{ep.path}` [{ep.kind}] — {ep.reason}")
        else:
            lines.append("- No explicit entry points detected.")

        lines.extend(["", "## API Endpoints"])
        if architecture.api_endpoints:
            for ep in architecture.api_endpoints:
                lines.append(
                    f"- `{ep.method} {ep.path}` → `{ep.handler}` "
                    f"(`{ep.file_path}:{ep.line_number}`, {ep.framework})"
                )
        else:
            lines.append("- No HTTP API endpoints detected.")

        lines.extend(["", "## Database Models & Schemas"])
        if architecture.database_models:
            for model in architecture.database_models:
                field_names = ", ".join(f.name for f in model.fields[:6])
                suffix = "..." if len(model.fields) > 6 else ""
                lines.append(
                    f"- **{model.name}** ({model.kind}) in `{model.file_path}:{model.line_number}` "
                    f"[{field_names}{suffix}]"
                )
        else:
            lines.append("- No database models or schemas detected.")

        lines.extend(["", "## Automated Tests", f"- {test_status}"])

        lines.extend(["", "## Potential Coding-Task Opportunities"])
        if opportunities:
            for idx, opp in enumerate(opportunities, start=1):
                files_str = ", ".join(f"`{f}`" for f in opp.affected_files)
                lines.append(
                    f"{idx}. **{opp.title}** (`{opp.category}`, difficulty: `{opp.suggested_difficulty}`) "
                    f"— {opp.rationale} (Files: {files_str})"
                )
        else:
            lines.append("- No immediate extension points flagged.")

        return "\n".join(lines)
