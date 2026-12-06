"""AST and structural architecture mapper for entry points, APIs, models, tests, and extension points."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from app.models.analysis import (
    ApiEndpoint,
    ArchitectureMap,
    DatabaseModel,
    EntryPoint,
    ExtensionPoint,
    ModelField,
    ScannedFile,
    TestFileInfo,
    TestSuiteSummary,
)

HTTP_METHODS = {"get", "post", "put", "delete", "patch", "options", "head"}

EXPRESS_ROUTE_RE = re.compile(
    r"\b(app|router)\.(get|post|put|delete|patch)\s*\(\s*['\"]([^'\"]+)['\"]",
    re.MULTILINE,
)
NEXT_ROUTE_EXPORT_RE = re.compile(
    r"\bexport\s+(?:async\s+)?function\s+(GET|POST|PUT|DELETE|PATCH)\b"
)
JS_TEST_RE = re.compile(r"\b(?:it|test)\s*\(\s*['\"]([^'\"]+)['\"]")
PRISMA_MODEL_RE = re.compile(r"model\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{([^}]*)\}", re.MULTILINE)
TODO_RE = re.compile(r"#\s*(TODO|FIXME|XXX)\b[:\s]*(.*)|//\s*(TODO|FIXME|XXX)\b[:\s]*(.*)")


class ArchitectureMapper:
    """Inspects source and test files to map application architecture."""

    def map_architecture(self, repo_path: str | Path, files: list[ScannedFile]) -> ArchitectureMap:
        root = Path(repo_path).resolve()

        entry_points: list[EntryPoint] = []
        api_endpoints: list[ApiEndpoint] = []
        database_models: list[DatabaseModel] = []
        test_files: list[TestFileInfo] = []
        extension_points: list[ExtensionPoint] = []

        for scanned in files:
            full_path = root / scanned.path
            if scanned.role == "asset":
                continue

            if scanned.language == "Python":
                content = self._safe_read(full_path)
                if content is None:
                    continue
                if scanned.role == "test":
                    test_info = self._inspect_python_test(scanned.path, content)
                    test_files.append(test_info)
                elif scanned.role == "source":
                    self._inspect_python_source(
                        scanned.path,
                        content,
                        entry_points,
                        api_endpoints,
                        database_models,
                        extension_points,
                    )
            elif scanned.language in {"TypeScript", "JavaScript"}:
                content = self._safe_read(full_path)
                if content is None:
                    continue
                if scanned.role == "test":
                    test_info = self._inspect_js_test(scanned.path, content)
                    test_files.append(test_info)
                elif scanned.role == "source":
                    self._inspect_js_source(
                        scanned.path,
                        content,
                        entry_points,
                        api_endpoints,
                        extension_points,
                    )
            elif scanned.language == "Prisma":
                content = self._safe_read(full_path)
                if content:
                    self._inspect_prisma(scanned.path, content, database_models)
            elif scanned.name.lower() == "index.html":
                entry_points.append(
                    EntryPoint(
                        path=scanned.path,
                        kind="frontend",
                        framework="HTML/SPA",
                        reason="Root HTML entry point",
                    )
                )

        tests_summary = self._summarize_tests(files, test_files)
        self._detect_structural_extension_points(
            api_endpoints, database_models, tests_summary, extension_points
        )

        return ArchitectureMap(
            entry_points=entry_points,
            api_endpoints=api_endpoints,
            database_models=database_models,
            tests=tests_summary,
            extension_points=extension_points,
        )

    def _safe_read(self, path: Path) -> str | None:
        try:
            return path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return None

    def _inspect_python_source(
        self,
        rel_path: str,
        content: str,
        entry_points: list[EntryPoint],
        api_endpoints: list[ApiEndpoint],
        database_models: list[DatabaseModel],
        extension_points: list[ExtensionPoint],
    ) -> None:
        try:
            tree = ast.parse(content, filename=rel_path)
        except SyntaxError:
            return

        # 1. Detect TODO/FIXME comments
        for idx, line in enumerate(content.splitlines(), start=1):
            match = TODO_RE.search(line)
            if match:
                tag = match.group(1) or match.group(3) or "TODO"
                msg = (match.group(2) or match.group(4) or "").strip()
                extension_points.append(
                    ExtensionPoint(
                        title=f"{tag} marker in {Path(rel_path).name}",
                        category="todo_marker",
                        file_path=rel_path,
                        line_number=idx,
                        description=msg or f"Unresolved {tag} comment found.",
                    )
                )

        # 2. Detect FastAPI() / Flask() / __main__ entry points
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id in {"FastAPI", "Flask"}:
                    entry_points.append(
                        EntryPoint(
                            path=rel_path,
                            kind="backend",
                            framework=node.func.id,
                            symbol=node.func.id,
                            reason=f"Instantiates {node.func.id}() application",
                        )
                    )
            elif isinstance(node, ast.If):
                if self._is_main_guard(node):
                    entry_points.append(
                        EntryPoint(
                            path=rel_path,
                            kind="cli" if "cli" in rel_path.lower() else "backend",
                            reason="Contains __main__ execution guard",
                        )
                    )
            elif isinstance(node, ast.Raise) and self._is_not_implemented(node):
                extension_points.append(
                    ExtensionPoint(
                        title=f"Unimplemented stub in {Path(rel_path).name}",
                        category="feature_extension",
                        file_path=rel_path,
                        line_number=node.lineno,
                        description="Raises NotImplementedError — ready for feature implementation.",
                    )
                )

        # 3. Inspect top-level & class-level definitions for routes and models
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self._extract_python_route(rel_path, node, api_endpoints)
            elif isinstance(node, ast.ClassDef):
                self._extract_python_model(rel_path, node, database_models)

    def _is_main_guard(self, node: ast.If) -> bool:
        test = node.test
        return (
            isinstance(test, ast.Compare)
            and isinstance(test.left, ast.Name)
            and test.left.id == "__name__"
            and len(test.comparators) == 1
            and isinstance(test.comparators[0], ast.Constant)
            and test.comparators[0].value == "__main__"
        )

    def _is_not_implemented(self, node: ast.Raise) -> bool:
        exc = node.exc
        if isinstance(exc, ast.Name) and exc.id == "NotImplementedError":
            return True
        if isinstance(exc, ast.Call) and isinstance(exc.func, ast.Name):
            return exc.func.id == "NotImplementedError"
        return False

    def _extract_python_route(
        self,
        rel_path: str,
        func_node: ast.FunctionDef | ast.AsyncFunctionDef,
        api_endpoints: list[ApiEndpoint],
    ) -> None:
        for dec in func_node.decorator_list:
            if not isinstance(dec, ast.Call) or not isinstance(dec.func, ast.Attribute):
                continue
            attr = dec.func.attr.lower()
            route_path = (
                dec.args[0].value
                if dec.args and isinstance(dec.args[0], ast.Constant) and isinstance(dec.args[0].value, str)
                else None
            )
            if not route_path:
                continue

            if attr in HTTP_METHODS:
                api_endpoints.append(
                    ApiEndpoint(
                        method=attr.upper(),
                        path=route_path,
                        handler=func_node.name,
                        file_path=rel_path,
                        line_number=func_node.lineno,
                        framework="FastAPI",
                    )
                )
            elif attr == "route":
                methods = self._extract_flask_methods(dec) or ["GET"]
                for m in methods:
                    api_endpoints.append(
                        ApiEndpoint(
                            method=m.upper(),
                            path=route_path,
                            handler=func_node.name,
                            file_path=rel_path,
                            line_number=func_node.lineno,
                            framework="Flask",
                        )
                    )

    def _extract_flask_methods(self, dec: ast.Call) -> list[str]:
        for kw in dec.keywords:
            if kw.arg == "methods" and isinstance(kw.value, (ast.List, ast.Tuple)):
                return [
                    elt.value
                    for elt in kw.value.elts
                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str)
                ]
        return []

    def _extract_python_model(
        self,
        rel_path: str,
        cls_node: ast.ClassDef,
        database_models: list[DatabaseModel],
    ) -> None:
        base_names = {self._get_name(b) for b in cls_node.bases}
        is_pydantic = "BaseModel" in base_names
        is_orm = bool(base_names & {"Base", "DeclarativeBase", "Model"})

        if not (is_pydantic or is_orm):
            return
        if "DeclarativeBase" in base_names and cls_node.name in {"Base", "DeclarativeBase"}:
            return

        table_name: str | None = None
        fields: list[ModelField] = []

        for stmt in cls_node.body:
            if isinstance(stmt, ast.Assign):
                for target in stmt.targets:
                    if isinstance(target, ast.Name) and target.id == "__tablename__":
                        if isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
                            table_name = stmt.value.value
                    elif isinstance(target, ast.Name) and is_orm:
                        fields.append(
                            ModelField(
                                name=target.id,
                                field_type=ast.unparse(stmt.value),
                            )
                        )
            elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                ann_str = ast.unparse(stmt.annotation)
                nullable = "None" in ann_str or "Optional" in ann_str
                fields.append(
                    ModelField(
                        name=stmt.target.id,
                        field_type=ann_str,
                        nullable=nullable,
                    )
                )

        database_models.append(
            DatabaseModel(
                name=cls_node.name,
                kind="pydantic_schema" if is_pydantic else "orm_model",
                file_path=rel_path,
                line_number=cls_node.lineno,
                table_name=table_name,
                fields=fields,
            )
        )

    def _get_name(self, node: ast.expr) -> str:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            return node.attr
        return ""

    def _inspect_js_source(
        self,
        rel_path: str,
        content: str,
        entry_points: list[EntryPoint],
        api_endpoints: list[ApiEndpoint],
        extension_points: list[ExtensionPoint],
    ) -> None:
        norm = rel_path.replace("\\", "/")
        lower = norm.lower()

        # Next.js App Router / React / Node entry points
        if lower.endswith(("app/layout.tsx", "app/layout.jsx", "src/app/layout.tsx", "src/app/page.tsx", "app/page.tsx")):
            entry_points.append(
                EntryPoint(
                    path=rel_path,
                    kind="frontend",
                    framework="Next.js",
                    reason="Next.js App Router page/layout entry point",
                )
            )
        elif lower.endswith(("src/main.tsx", "src/main.ts", "src/index.tsx", "src/app.tsx")):
            entry_points.append(
                EntryPoint(
                    path=rel_path,
                    kind="frontend",
                    framework="React",
                    reason="Frontend application root module",
                )
            )
        elif lower.endswith(("server.ts", "server.js", "src/server.ts", "src/index.ts")) and "express" in content.lower():
            entry_points.append(
                EntryPoint(
                    path=rel_path,
                    kind="backend",
                    framework="Express",
                    reason="Node.js Express server entry point",
                )
            )

        # Next.js API route handlers: app/api/**/route.ts(x|js)
        if re.search(r"(^|/)app/api/.*/route\.(ts|tsx|js|jsx)$", lower):
            route_path = "/" + re.sub(r"^.*?app/", "", lower)
            route_path = re.sub(r"/route\.(ts|tsx|js|jsx)$", "", route_path)
            for match in NEXT_ROUTE_EXPORT_RE.finditer(content):
                line_no = content[: match.start()].count("\n") + 1
                api_endpoints.append(
                    ApiEndpoint(
                        method=match.group(1),
                        path=route_path,
                        handler=match.group(1),
                        file_path=rel_path,
                        line_number=line_no,
                        framework="Next.js App Router",
                    )
                )

        # Express / Router routes
        for match in EXPRESS_ROUTE_RE.finditer(content):
            line_no = content[: match.start()].count("\n") + 1
            api_endpoints.append(
                ApiEndpoint(
                    method=match.group(2).upper(),
                    path=match.group(3),
                    handler=f"{match.group(1)}.{match.group(2)}",
                    file_path=rel_path,
                    line_number=line_no,
                    framework="Express",
                )
            )

        # TODO/FIXME comments
        for idx, line in enumerate(content.splitlines(), start=1):
            match = TODO_RE.search(line)
            if match:
                tag = match.group(1) or match.group(3) or "TODO"
                msg = (match.group(2) or match.group(4) or "").strip()
                extension_points.append(
                    ExtensionPoint(
                        title=f"{tag} marker in {Path(rel_path).name}",
                        category="todo_marker",
                        file_path=rel_path,
                        line_number=idx,
                        description=msg or f"Unresolved {tag} comment found.",
                    )
                )

    def _inspect_prisma(
        self, rel_path: str, content: str, database_models: list[DatabaseModel]
    ) -> None:
        for match in PRISMA_MODEL_RE.finditer(content):
            model_name = match.group(1)
            body = match.group(2)
            line_no = content[: match.start()].count("\n") + 1
            fields: list[ModelField] = []
            for raw_line in body.splitlines():
                line = raw_line.strip()
                if not line or line.startswith(("//", "@@")):
                    continue
                parts = line.split()
                if len(parts) >= 2:
                    ftype = parts[1]
                    fields.append(
                        ModelField(
                            name=parts[0],
                            field_type=ftype.rstrip("?"),
                            nullable=ftype.endswith("?"),
                        )
                    )
            database_models.append(
                DatabaseModel(
                    name=model_name,
                    kind="prisma_model",
                    file_path=rel_path,
                    line_number=line_no,
                    table_name=model_name.lower(),
                    fields=fields,
                )
            )

    def _inspect_python_test(self, rel_path: str, content: str) -> TestFileInfo:
        test_names: list[str] = []
        try:
            tree = ast.parse(content, filename=rel_path)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                    test_names.append(node.name)
        except SyntaxError:
            pass

        return TestFileInfo(
            path=rel_path,
            framework="pytest" if "pytest" in content or test_names else "unittest",
            test_count=len(test_names),
            test_names=test_names,
        )

    def _inspect_js_test(self, rel_path: str, content: str) -> TestFileInfo:
        test_names = [m.group(1) for m in JS_TEST_RE.finditer(content)]
        framework = "vitest" if "vitest" in content else ("playwright" if "playwright" in content else "jest")
        return TestFileInfo(
            path=rel_path,
            framework=framework,
            test_count=len(test_names),
            test_names=test_names,
        )

    def _summarize_tests(
        self, files: list[ScannedFile], test_files: list[TestFileInfo]
    ) -> TestSuiteSummary:
        test_stems = {
            Path(tf.path).stem.replace("test_", "").replace("_test", "").replace(".test", "").replace(".spec", "").lower()
            for tf in test_files
        }
        untested: list[str] = []
        for f in files:
            if f.role != "source" or f.language not in {"Python", "TypeScript", "JavaScript"}:
                continue
            stem = Path(f.path).stem.lower()
            if stem in {"__init__", "config", "settings", "layout", "types"}:
                continue
            if stem not in test_stems:
                untested.append(f.path)

        frameworks = sorted({tf.framework for tf in test_files})
        return TestSuiteSummary(
            total_test_files=len(test_files),
            total_test_cases=sum(tf.test_count for tf in test_files),
            frameworks=frameworks,
            test_files=test_files,
            untested_source_modules=untested,
        )

    def _detect_structural_extension_points(
        self,
        api_endpoints: list[ApiEndpoint],
        database_models: list[DatabaseModel],
        tests_summary: TestSuiteSummary,
        extension_points: list[ExtensionPoint],
    ) -> None:
        for mod_path in tests_summary.untested_source_modules[:10]:
            extension_points.append(
                ExtensionPoint(
                    title=f"Add automated tests for {Path(mod_path).name}",
                    category="missing_tests",
                    file_path=mod_path,
                    description=f"No matching unit/integration test file detected for `{mod_path}`.",
                )
            )

        endpoint_paths = " ".join(ep.path.lower() for ep in api_endpoints)
        for model in database_models:
            if model.kind in {"orm_model", "prisma_model"}:
                model_slug = (model.table_name or model.name).lower()
                if model_slug not in endpoint_paths and f"{model_slug}s" not in endpoint_paths:
                    extension_points.append(
                        ExtensionPoint(
                            title=f"Expose API endpoints for {model.name}",
                            category="feature_extension",
                            file_path=model.file_path,
                            line_number=model.line_number,
                            description=f"Database model `{model.name}` has no matching REST route detected.",
                            affected_symbols=[model.name],
                        )
                    )
