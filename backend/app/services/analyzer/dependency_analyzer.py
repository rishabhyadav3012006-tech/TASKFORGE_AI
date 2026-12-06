"""Dependency and framework analyzer for Python, JavaScript/TypeScript, and Go manifests."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

from app.models.analysis import (
    DependencyItem,
    DependencyReport,
    FrameworkInfo,
    PackageManifest,
    ScannedFile,
)

FRAMEWORK_RULES: list[tuple[str, str, str, str]] = [
    # (package_key_lower, display_name, category, ecosystem)
    ("fastapi", "FastAPI", "backend", "python"),
    ("django", "Django", "backend", "python"),
    ("flask", "Flask", "backend", "python"),
    ("starlette", "Starlette", "backend", "python"),
    ("sqlalchemy", "SQLAlchemy", "database", "python"),
    ("alembic", "Alembic", "database", "python"),
    ("pydantic", "Pydantic", "backend", "python"),
    ("celery", "Celery", "queue", "python"),
    ("redis", "Redis", "queue", "python"),
    ("psycopg", "PostgreSQL (psycopg)", "database", "python"),
    ("asyncpg", "PostgreSQL (asyncpg)", "database", "python"),
    ("pgvector", "pgvector", "database", "python"),
    ("pytest", "Pytest", "testing", "python"),
    ("ruff", "Ruff", "tooling", "python"),
    ("openai", "OpenAI SDK", "ai", "python"),
    ("anthropic", "Anthropic SDK", "ai", "python"),
    ("next", "Next.js", "fullstack", "node"),
    ("react", "React", "frontend", "node"),
    ("express", "Express", "backend", "node"),
    ("@nestjs/core", "NestJS", "backend", "node"),
    ("tailwindcss", "Tailwind CSS", "styling", "node"),
    ("framer-motion", "Framer Motion", "frontend", "node"),
    ("lucide-react", "Lucide React", "frontend", "node"),
    ("recharts", "Recharts", "frontend", "node"),
    ("react-hook-form", "React Hook Form", "frontend", "node"),
    ("zod", "Zod", "tooling", "node"),
    ("prisma", "Prisma", "database", "node"),
    ("@prisma/client", "Prisma Client", "database", "node"),
    ("typeorm", "TypeORM", "database", "node"),
    ("mongoose", "Mongoose", "database", "node"),
    ("jest", "Jest", "testing", "node"),
    ("vitest", "Vitest", "testing", "node"),
    ("@playwright/test", "Playwright", "testing", "node"),
    ("playwright", "Playwright", "testing", "node"),
    ("eslint", "ESLint", "tooling", "node"),
    ("typescript", "TypeScript", "tooling", "node"),
]

REQUIREMENT_LINE_RE = re.compile(r"^\s*([A-Za-z0-9_.\-\[\]]+)\s*([<>=!~].+)?$")


class DependencyAnalyzer:
    """Parses package manifests and identifies frameworks in a repository."""

    def analyze(self, repo_path: str | Path, files: list[ScannedFile]) -> DependencyReport:
        root = Path(repo_path).resolve()
        manifests: list[PackageManifest] = []

        for scanned in files:
            lower_name = scanned.name.lower()
            full_path = root / scanned.path

            if lower_name == "package.json":
                manifest = self._parse_package_json(full_path, scanned.path)
                if manifest:
                    manifests.append(manifest)
            elif lower_name == "pyproject.toml":
                manifest = self._parse_pyproject_toml(full_path, scanned.path)
                if manifest:
                    manifests.append(manifest)
            elif lower_name == "requirements.txt" or (
                lower_name.startswith("requirements-") and lower_name.endswith(".txt")
            ):
                manifest = self._parse_requirements_txt(full_path, scanned.path)
                if manifest:
                    manifests.append(manifest)

        frameworks = self._detect_frameworks(manifests, files)
        total_deps = sum(len(m.dependencies) for m in manifests)

        return DependencyReport(
            manifests=manifests,
            frameworks=frameworks,
            total_dependencies=total_deps,
        )

    def _parse_package_json(self, path: Path, rel_path: str) -> PackageManifest | None:
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
        except (OSError, json.JSONDecodeError):
            return None

        if not isinstance(data, dict):
            return None

        deps: list[DependencyItem] = []
        scope_map = [
            ("dependencies", "runtime"),
            ("devDependencies", "dev"),
            ("peerDependencies", "peer"),
            ("optionalDependencies", "optional"),
        ]
        for key, scope in scope_map:
            section = data.get(key)
            if isinstance(section, dict):
                for name, version in sorted(section.items()):
                    deps.append(
                        DependencyItem(
                            name=str(name),
                            version_spec=str(version),
                            scope=scope,  # type: ignore[arg-type]
                            ecosystem="node",
                        )
                    )

        scripts = data.get("scripts")
        clean_scripts = (
            {str(k): str(v) for k, v in scripts.items()} if isinstance(scripts, dict) else {}
        )

        return PackageManifest(
            path=rel_path,
            ecosystem="node",
            package_name=data.get("name"),
            version=data.get("version"),
            scripts=clean_scripts,
            dependencies=deps,
        )

    def _parse_pyproject_toml(self, path: Path, rel_path: str) -> PackageManifest | None:
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8", errors="ignore"))
        except (OSError, tomllib.TOMLDecodeError):
            return None

        deps: list[DependencyItem] = []
        project = data.get("project", {})
        if isinstance(project, dict):
            for raw_dep in project.get("dependencies", []) or []:
                item = self._parse_pep508_dep(str(raw_dep), "runtime")
                if item:
                    deps.append(item)

            opt_deps = project.get("optional-dependencies", {})
            if isinstance(opt_deps, dict):
                for group, group_deps in opt_deps.items():
                    scope = "dev" if group in {"dev", "test", "testing", "lint"} else "optional"
                    for raw_dep in group_deps or []:
                        item = self._parse_pep508_dep(str(raw_dep), scope)  # type: ignore[arg-type]
                        if item:
                            deps.append(item)

        poetry = data.get("tool", {}).get("poetry", {})
        if isinstance(poetry, dict):
            for name, spec in (poetry.get("dependencies") or {}).items():
                if str(name).lower() == "python":
                    continue
                deps.append(
                    DependencyItem(
                        name=str(name),
                        version_spec=str(spec) if not isinstance(spec, dict) else str(spec.get("version", "*")),
                        scope="runtime",
                        ecosystem="python",
                    )
                )
            for name, spec in (poetry.get("dev-dependencies") or {}).items():
                deps.append(
                    DependencyItem(
                        name=str(name),
                        version_spec=str(spec) if not isinstance(spec, dict) else str(spec.get("version", "*")),
                        scope="dev",
                        ecosystem="python",
                    )
                )

        return PackageManifest(
            path=rel_path,
            ecosystem="python",
            package_name=project.get("name") or poetry.get("name"),
            version=project.get("version") or poetry.get("version"),
            dependencies=deps,
        )

    def _parse_requirements_txt(self, path: Path, rel_path: str) -> PackageManifest | None:
        try:
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            return None

        deps: list[DependencyItem] = []
        for raw_line in lines:
            line = raw_line.split("#", 1)[0].strip()
            if not line or line.startswith(("-r", "--", "-e", "git+")):
                continue
            item = self._parse_pep508_dep(line, "runtime")
            if item:
                deps.append(item)

        return PackageManifest(
            path=rel_path,
            ecosystem="python",
            dependencies=deps,
        )

    def _parse_pep508_dep(
        self, raw_dep: str, scope: str
    ) -> DependencyItem | None:
        cleaned = raw_dep.split(";", 1)[0].strip()
        match = REQUIREMENT_LINE_RE.match(cleaned)
        if not match:
            return None
        raw_name = match.group(1)
        base_name = raw_name.split("[", 1)[0].strip()
        version_spec = (match.group(2) or "*").strip()
        return DependencyItem(
            name=base_name,
            version_spec=version_spec,
            scope=scope,  # type: ignore[arg-type]
            ecosystem="python",
        )

    def _detect_frameworks(
        self, manifests: list[PackageManifest], files: list[ScannedFile]
    ) -> list[FrameworkInfo]:
        detected: dict[str, FrameworkInfo] = {}
        dep_index: dict[tuple[str, str], str] = {}

        for manifest in manifests:
            for dep in manifest.dependencies:
                dep_index[(manifest.ecosystem, dep.name.lower())] = manifest.path

        for pkg_key, display_name, category, ecosystem in FRAMEWORK_RULES:
            manifest_path = dep_index.get((ecosystem, pkg_key))
            if manifest_path:
                detected[display_name] = FrameworkInfo(
                    name=display_name,
                    category=category,  # type: ignore[arg-type]
                    ecosystem=ecosystem,
                    evidence=f"Declared in {manifest_path}",
                )

        # Config-file based framework hints
        file_names = {f.name.lower(): f.path for f in files}
        for cfg_prefix, display_name, category, ecosystem in [
            ("next.config.", "Next.js", "fullstack", "node"),
            ("tailwind.config.", "Tailwind CSS", "styling", "node"),
            ("vite.config.", "Vite", "tooling", "node"),
            ("pytest.ini", "Pytest", "testing", "python"),
        ]:
            for fname, fpath in file_names.items():
                if fname.startswith(cfg_prefix) and display_name not in detected:
                    detected[display_name] = FrameworkInfo(
                        name=display_name,
                        category=category,  # type: ignore[arg-type]
                        ecosystem=ecosystem,
                        evidence=f"Config file {fpath}",
                    )

        return sorted(detected.values(), key=lambda fw: (fw.category, fw.name))
