"""Read-only repository file scanner, tree builder, and language detector."""

from __future__ import annotations

import fnmatch
from collections import defaultdict
from pathlib import Path

from app.models.analysis import (
    FileRole,
    FileTreeNode,
    LanguageStat,
    ScannedFile,
    ScanResult,
)

DEFAULT_IGNORED_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "node_modules",
        ".venv",
        "venv",
        "env",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".next",
        ".nuxt",
        "dist",
        "build",
        "out",
        "coverage",
        "htmlcov",
        ".turbo",
        ".taskforge_tmp",
    }
)

EXTENSION_LANGUAGE_MAP: dict[str, str] = {
    ".py": "Python",
    ".pyi": "Python",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".json": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".toml": "TOML",
    ".md": "Markdown",
    ".mdx": "Markdown",
    ".sql": "SQL",
    ".prisma": "Prisma",
    ".html": "HTML",
    ".htm": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sass": "SCSS",
    ".sh": "Shell",
    ".bash": "Shell",
    ".ps1": "PowerShell",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".kt": "Kotlin",
    ".rb": "Ruby",
    ".php": "PHP",
    ".cs": "C#",
    ".cpp": "C++",
    ".c": "C",
    ".h": "C/C++ Header",
    ".env": "Env",
    ".txt": "Text",
}

SPECIAL_FILENAME_LANGUAGE_MAP: dict[str, str] = {
    "dockerfile": "Docker",
    "makefile": "Makefile",
    "procfile": "Procfile",
    ".gitignore": "Git",
    ".dockerignore": "Docker",
}

BINARY_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".ico",
        ".svg",
        ".woff",
        ".woff2",
        ".ttf",
        ".eot",
        ".pdf",
        ".zip",
        ".tar",
        ".gz",
        ".pyc",
        ".pyo",
        ".so",
        ".dll",
        ".exe",
        ".db",
        ".sqlite",
        ".sqlite3",
    }
)

CONFIG_FILENAMES: frozenset[str] = frozenset(
    {
        "package.json",
        "package-lock.json",
        "pnpm-lock.yaml",
        "yarn.lock",
        "tsconfig.json",
        "pyproject.toml",
        "setup.py",
        "setup.cfg",
        "requirements.txt",
        "dockerfile",
        "docker-compose.yml",
        "docker-compose.yaml",
        "next.config.js",
        "next.config.mjs",
        "next.config.ts",
        "tailwind.config.js",
        "tailwind.config.ts",
        "vite.config.ts",
        "vite.config.js",
        "pytest.ini",
        ".eslintrc.json",
        ".env.example",
    }
)


class FileScanner:
    """Scans a repository directory without modifying any files."""

    def __init__(self, max_file_size_bytes: int = 1_048_576) -> None:
        self.max_file_size_bytes = max_file_size_bytes

    def scan(self, repo_path: str | Path) -> ScanResult:
        """Scan `repo_path` and return file tree, file list, and language stats."""
        root = Path(repo_path).resolve()
        if not root.exists() or not root.is_dir():
            raise ValueError(f"Repository path does not exist or is not a directory: {root}")

        gitignore_patterns = self._load_gitignore(root)
        scanned_files: list[ScannedFile] = []
        dir_count = 0

        def walk(current_dir: Path, rel_dir: str) -> FileTreeNode:
            nonlocal dir_count
            children: list[FileTreeNode] = []

            try:
                entries = sorted(
                    current_dir.iterdir(),
                    key=lambda p: (not p.is_dir(), p.name.lower()),
                )
            except PermissionError:
                entries = []

            for entry in entries:
                if entry.is_symlink():
                    continue

                rel_path = f"{rel_dir}/{entry.name}" if rel_dir else entry.name
                if entry.is_dir():
                    if self._is_ignored_dir(entry.name, rel_path, gitignore_patterns):
                        continue
                    dir_count += 1
                    children.append(walk(entry, rel_path))
                elif entry.is_file():
                    if self._is_ignored_file(entry.name, rel_path, gitignore_patterns):
                        continue
                    scanned = self._inspect_file(entry, rel_path)
                    scanned_files.append(scanned)
                    children.append(
                        FileTreeNode(
                            name=entry.name,
                            path=rel_path,
                            node_type="file",
                            language=scanned.language,
                            size_bytes=scanned.size_bytes,
                        )
                    )

            return FileTreeNode(
                name=current_dir.name,
                path=rel_dir or ".",
                node_type="directory",
                children=children,
            )

        file_tree = walk(root, "")
        languages = self._compute_language_stats(scanned_files)
        total_lines = sum(f.line_count for f in scanned_files)
        total_bytes = sum(f.size_bytes for f in scanned_files)

        return ScanResult(
            root_path=str(root),
            total_files=len(scanned_files),
            total_directories=dir_count,
            total_lines=total_lines,
            total_bytes=total_bytes,
            languages=languages,
            files=scanned_files,
            file_tree=file_tree,
        )

    def _load_gitignore(self, root: Path) -> list[str]:
        gitignore_path = root / ".gitignore"
        if not gitignore_path.is_file():
            return []
        patterns: list[str] = []
        try:
            for raw_line in gitignore_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = raw_line.strip()
                if not line or line.startswith(("#", "!")):
                    continue
                patterns.append(line.rstrip("/"))
        except OSError:
            return []
        return patterns

    def _is_ignored_dir(self, name: str, rel_path: str, patterns: list[str]) -> bool:
        if name in DEFAULT_IGNORED_DIRS:
            return True
        return self._matches_patterns(name, rel_path, patterns)

    def _is_ignored_file(self, name: str, rel_path: str, patterns: list[str]) -> bool:
        return self._matches_patterns(name, rel_path, patterns)

    def _matches_patterns(self, name: str, rel_path: str, patterns: list[str]) -> bool:
        for pattern in patterns:
            clean = pattern.lstrip("/")
            if fnmatch.fnmatch(name, clean) or fnmatch.fnmatch(rel_path, clean):
                return True
        return False

    def _inspect_file(self, path: Path, rel_path: str) -> ScannedFile:
        try:
            size_bytes = path.stat().st_size
        except OSError:
            size_bytes = 0

        ext = path.suffix.lower()
        language = self._detect_language(path.name, ext)
        role = self._classify_role(rel_path, path.name, ext)
        line_count = self._count_lines(path, ext, size_bytes)

        return ScannedFile(
            path=rel_path,
            name=path.name,
            extension=ext,
            size_bytes=size_bytes,
            line_count=line_count,
            language=language,
            role=role,
        )

    def _detect_language(self, filename: str, ext: str) -> str:
        lower_name = filename.lower()
        if lower_name in SPECIAL_FILENAME_LANGUAGE_MAP:
            return SPECIAL_FILENAME_LANGUAGE_MAP[lower_name]
        if lower_name.startswith("dockerfile"):
            return "Docker"
        if lower_name.startswith(".env"):
            return "Env"
        return EXTENSION_LANGUAGE_MAP.get(ext, "Other")

    def _classify_role(self, rel_path: str, filename: str, ext: str) -> FileRole:
        lower_path = rel_path.lower()
        lower_name = filename.lower()
        parts = lower_path.split("/")

        if ext in BINARY_EXTENSIONS and ext != ".svg":
            return "asset"
        if "migrations" in parts or "alembic" in parts or ext == ".prisma":
            return "migration"
        if (
            "test" in parts
            or "tests" in parts
            or "__tests__" in parts
            or "e2e" in parts
            or lower_name.startswith("test_")
            or lower_name.endswith("_test.py")
            or ".test." in lower_name
            or ".spec." in lower_name
        ):
            return "test"
        if lower_name in CONFIG_FILENAMES or ext in {".json", ".yaml", ".yml", ".toml", ".ini", ".env"}:
            return "config"
        if ext in {".md", ".mdx", ".rst", ".txt"} or "docs" in parts:
            return "docs"
        if ext in {
            ".py",
            ".ts",
            ".tsx",
            ".js",
            ".jsx",
            ".mjs",
            ".cjs",
            ".go",
            ".rs",
            ".java",
            ".kt",
            ".rb",
            ".php",
            ".cs",
            ".sql",
            ".html",
            ".css",
            ".scss",
        }:
            return "source"
        return "other"

    def _count_lines(self, path: Path, ext: str, size_bytes: int) -> int:
        if ext in BINARY_EXTENSIONS or size_bytes == 0 or size_bytes > self.max_file_size_bytes:
            return 0
        try:
            with path.open("r", encoding="utf-8", errors="ignore") as handle:
                return sum(1 for _ in handle)
        except OSError:
            return 0

    def _compute_language_stats(self, files: list[ScannedFile]) -> list[LanguageStat]:
        code_files = [f for f in files if f.language not in {"Other"}]
        total_bytes = sum(f.size_bytes for f in code_files) or 1

        grouped: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "lines": 0, "bytes": 0})
        for f in code_files:
            grouped[f.language]["files"] += 1
            grouped[f.language]["lines"] += f.line_count
            grouped[f.language]["bytes"] += f.size_bytes

        stats = [
            LanguageStat(
                language=lang,
                file_count=vals["files"],
                line_count=vals["lines"],
                total_bytes=vals["bytes"],
                percentage=round((vals["bytes"] / total_bytes) * 100.0, 2),
            )
            for lang, vals in grouped.items()
        ]
        stats.sort(key=lambda item: (-item.line_count, -item.total_bytes, item.language))
        return stats
