"""Isolated compilation, integration, and requirement verifier for ReferenceSolutions."""

from __future__ import annotations

import ast
import importlib.util
import json
import py_compile
import shutil
import sys
import tempfile
from pathlib import Path

from app.models.solutions import FileChange, SolutionVerificationResult
from app.models.tasks import CodingTask


class SolutionVerifier:
    """Verifies a candidate ReferenceSolution in an isolated temporary workspace."""

    def verify(
        self,
        repo_path: str | Path,
        task: CodingTask,
        changes: list[FileChange],
    ) -> SolutionVerificationResult:
        """Apply `changes` to a temp copy of `repo_path` and verify compilation & integration."""
        errors: list[str] = []
        requirement_checks: list[str] = []

        if not changes:
            return SolutionVerificationResult(
                compiles=False,
                imports_valid=False,
                scope_valid=False,
                preserves_existing_symbols=False,
                errors=["No implementation file changes were produced."],
            )

        scope_valid, scope_errors = self._check_scope(task, changes)
        errors.extend(scope_errors)

        root = Path(repo_path).resolve()
        with tempfile.TemporaryDirectory(prefix="taskforge_verify_") as tmp_dir:
            tmp_root = Path(tmp_dir) / "repo"
            shutil.copytree(
                root,
                tmp_root,
                ignore=shutil.ignore_patterns(
                    ".git", "node_modules", ".venv", "venv", "__pycache__", ".next", "dist", "build"
                ),
            )

            # Apply candidate changes inside isolated temp copy
            for change in changes:
                target = (tmp_root / change.file_path).resolve()
                if tmp_root.resolve() not in target.parents and target != tmp_root.resolve():
                    errors.append(f"Path traversal blocked: {change.file_path}")
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(change.updated_content, encoding="utf-8")

            compiles, compile_errors = self._check_compilation(tmp_root, changes)
            errors.extend(compile_errors)

            imports_valid, import_errors = self._check_imports(tmp_root, changes)
            errors.extend(import_errors)

            preserves_symbols, symbol_errors = self._check_symbol_preservation(changes)
            errors.extend(symbol_errors)

            if compiles:
                requirement_checks.append("All modified files compile without syntax errors.")
            if imports_valid:
                requirement_checks.append("All module imports resolve cleanly.")
            if scope_valid:
                requirement_checks.append("Changes stay within expected task file scope.")
            if preserves_symbols:
                requirement_checks.append("Existing public functions and classes are preserved.")

        return SolutionVerificationResult(
            compiles=compiles,
            imports_valid=imports_valid,
            scope_valid=scope_valid,
            preserves_existing_symbols=preserves_symbols,
            requirement_checks=requirement_checks,
            errors=errors,
        )

    def _check_scope(
        self, task: CodingTask, changes: list[FileChange]
    ) -> tuple[bool, list[str]]:
        expected = {p.replace("\\", "/").lstrip("./") for p in task.expected_modified_files}
        errors: list[str] = []
        for change in changes:
            norm = change.file_path.replace("\\", "/").lstrip("./")
            fname = Path(norm).name.lower()
            is_test = fname.startswith("test_") or ".test." in fname or ".spec." in fname
            if norm not in expected and not is_test:
                errors.append(f"Out-of-scope file modified: '{change.file_path}'")
        return (len(errors) == 0, errors)

    def _check_compilation(
        self, tmp_root: Path, changes: list[FileChange]
    ) -> tuple[bool, list[str]]:
        errors: list[str] = []
        for change in changes:
            target = tmp_root / change.file_path
            suffix = target.suffix.lower()

            if suffix == ".py":
                try:
                    ast.parse(change.updated_content, filename=change.file_path)
                    py_compile.compile(str(target), doraise=True)
                except (SyntaxError, py_compile.PyCompileError) as exc:
                    errors.append(f"Python compile error in {change.file_path}: {exc}")
            elif suffix == ".json":
                try:
                    json.loads(change.updated_content)
                except json.JSONDecodeError as exc:
                    errors.append(f"Invalid JSON in {change.file_path}: {exc}")
            elif suffix in {".ts", ".tsx", ".js", ".jsx"} and not self._balanced_delimiters(
                change.updated_content
            ):
                errors.append(
                    f"Unbalanced braces/parentheses in {change.file_path}"
                )

        return (len(errors) == 0, errors)

    def _check_imports(
        self, tmp_root: Path, changes: list[FileChange]
    ) -> tuple[bool, list[str]]:
        errors: list[str] = []
        sys_path_added = False
        tmp_str = str(tmp_root)
        if tmp_str not in sys.path:
            sys.path.insert(0, tmp_str)
            sys_path_added = True

        try:
            for change in changes:
                if not change.file_path.endswith(".py"):
                    continue
                try:
                    tree = ast.parse(change.updated_content)
                except SyntaxError:
                    continue

                for node in ast.walk(tree):
                    top_pkg: str | None = None
                    if isinstance(node, ast.Import) and node.names:
                        top_pkg = node.names[0].name.split(".")[0]
                    elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                        top_pkg = node.module.split(".")[0]

                    if top_pkg and not self._module_resolvable(tmp_root, top_pkg):
                        errors.append(
                            f"Unresolved import '{top_pkg}' in {change.file_path}"
                        )
        finally:
            if sys_path_added and tmp_str in sys.path:
                sys.path.remove(tmp_str)

        return (len(errors) == 0, errors)

    def _module_resolvable(self, tmp_root: Path, top_pkg: str) -> bool:
        if top_pkg in sys.stdlib_module_names:
            return True
        if (tmp_root / f"{top_pkg}.py").is_file() or (tmp_root / top_pkg / "__init__.py").is_file():
            return True
        # Check nested package directories (e.g. backend/app)
        for sub in tmp_root.iterdir():
            if sub.is_dir() and (
                (sub / f"{top_pkg}.py").is_file() or (sub / top_pkg / "__init__.py").is_file()
            ):
                return True
        try:
            return importlib.util.find_spec(top_pkg) is not None
        except (ImportError, ValueError):
            return False

    def _check_symbol_preservation(
        self, changes: list[FileChange]
    ) -> tuple[bool, list[str]]:
        errors: list[str] = []
        for change in changes:
            if not change.file_path.endswith(".py") or not change.original_content:
                continue
            orig_syms = self._top_level_symbols(change.original_content)
            new_syms = self._top_level_symbols(change.updated_content)
            missing = orig_syms - new_syms
            if missing:
                errors.append(
                    f"Existing symbols removed in {change.file_path}: {sorted(missing)}"
                )
        return (len(errors) == 0, errors)

    def _top_level_symbols(self, content: str) -> set[str]:
        try:
            tree = ast.parse(content)
        except SyntaxError:
            return set()
        return {
            node.name
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            and not node.name.startswith("_")
        }

    def _balanced_delimiters(self, text: str) -> bool:
        pairs = {"(": ")", "{": "}", "[": "]"}
        closing = set(pairs.values())
        stack: list[str] = []
        in_str: str | None = None
        escape = False
        for ch in text:
            if escape:
                escape = False
                continue
            if ch == "\\" and in_str is not None:
                escape = True
                continue
            if in_str is not None:
                if ch == in_str:
                    in_str = None
                continue
            if ch in ("'", '"', "`"):
                in_str = ch
                continue
            if ch in pairs:
                stack.append(pairs[ch])
            elif ch in closing and (not stack or stack.pop() != ch):
                return False
        return len(stack) == 0
