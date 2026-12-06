"""Comprehensive tests for Phase 1 Repository Inspection & Project Architecture."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.cli import main as cli_main
from app.main import app
from app.services.analyzer import (
    ArchitectureMapper,
    DependencyAnalyzer,
    FileScanner,
    RepositoryAnalyzer,
)


def _create_sample_ecommerce_repo(root: Path) -> Path:
    """Create a realistic multi-language e-commerce repository fixture."""
    (root / ".gitignore").write_text("node_modules/\n.venv/\n*.log\n", encoding="utf-8")
    (root / "ignored.log").write_text("should be ignored\n", encoding="utf-8")

    # Ignored directory
    nm = root / "node_modules" / "pkg"
    nm.mkdir(parents=True)
    (nm / "index.js").write_text("module.exports = {};\n", encoding="utf-8")

    # Backend Python FastAPI files
    backend = root / "backend"
    backend.mkdir()
    (backend / "pyproject.toml").write_text(
        """
[project]
name = "shop-api"
version = "0.2.0"
dependencies = [
  "fastapi>=0.115.0",
  "sqlalchemy>=2.0.0",
  "pydantic>=2.9.0",
]

[project.optional-dependencies]
dev = ["pytest>=8.0.0"]
""".strip(),
        encoding="utf-8",
    )
    (backend / "main.py").write_text(
        """
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

class OrderCreate(BaseModel):
    item_id: int
    quantity: int

@app.get("/health")
def health():
    return {"ok": True}

@app.post("/orders")
def create_order(payload: OrderCreate):
    # TODO: apply coupon discount before saving
    return {"item_id": payload.item_id, "quantity": payload.quantity}
""".strip(),
        encoding="utf-8",
    )
    (backend / "models.py").write_text(
        """
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    pass

class Coupon(Base):
    __tablename__ = "coupons"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(unique=True)
""".strip(),
        encoding="utf-8",
    )
    (backend / "discount_service.py").write_text(
        """
def calculate_discount(total: float, percent: float) -> float:
    raise NotImplementedError("Discount calculation not implemented yet")
""".strip(),
        encoding="utf-8",
    )

    tests_dir = root / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_main.py").write_text(
        """
def test_health_check():
    assert True

def test_create_order():
    assert 1 + 1 == 2
""".strip(),
        encoding="utf-8",
    )

    # Frontend Next.js files
    frontend = root / "frontend"
    (frontend / "app" / "api" / "cart").mkdir(parents=True)
    (frontend / "package.json").write_text(
        json.dumps(
            {
                "name": "shop-web",
                "version": "1.0.0",
                "scripts": {"dev": "next dev", "test": "vitest"},
                "dependencies": {"next": "15.0.0", "react": "19.0.0"},
                "devDependencies": {"vitest": "2.0.0", "typescript": "5.6.0"},
            }
        ),
        encoding="utf-8",
    )
    (frontend / "app" / "layout.tsx").write_text(
        "export default function RootLayout({ children }: { children: any }) { return children; }\n",
        encoding="utf-8",
    )
    (frontend / "app" / "api" / "cart" / "route.ts").write_text(
        """
export async function GET() {
  return Response.json({ items: [] });
}
export async function POST() {
  return Response.json({ added: true });
}
""".strip(),
        encoding="utf-8",
    )
    (frontend / "cart.test.ts").write_text(
        """
import { describe, it, expect } from "vitest";
it("adds item to cart", () => {
  expect(1).toBe(1);
});
""".strip(),
        encoding="utf-8",
    )

    return root


def test_file_scanner_builds_tree_and_respects_ignores(tmp_path: Path) -> None:
    repo = _create_sample_ecommerce_repo(tmp_path)
    scanner = FileScanner()
    result = scanner.scan(repo)

    paths = {f.path for f in result.files}
    assert "backend/main.py" in paths
    assert "frontend/app/layout.tsx" in paths
    assert "node_modules/pkg/index.js" not in paths
    assert "ignored.log" not in paths

    detected_langs = {lang.language for lang in result.languages}
    assert {"Python", "TypeScript"}.issubset(detected_langs)
    assert result.file_tree.node_type == "directory"
    assert result.total_files == len(result.files)


def test_dependency_analyzer_detects_python_and_node_frameworks(tmp_path: Path) -> None:
    repo = _create_sample_ecommerce_repo(tmp_path)
    scan = FileScanner().scan(repo)
    dep_report = DependencyAnalyzer().analyze(repo, scan.files)

    assert len(dep_report.manifests) == 2
    fw_names = {fw.name for fw in dep_report.frameworks}
    assert {"FastAPI", "SQLAlchemy", "Pydantic", "Pytest", "Next.js", "React", "Vitest"}.issubset(
        fw_names
    )


def test_architecture_mapper_detects_endpoints_models_tests_and_extensions(tmp_path: Path) -> None:
    repo = _create_sample_ecommerce_repo(tmp_path)
    scan = FileScanner().scan(repo)
    arch = ArchitectureMapper().map_architecture(repo, scan.files)

    entry_paths = {ep.path for ep in arch.entry_points}
    assert "backend/main.py" in entry_paths
    assert "frontend/app/layout.tsx" in entry_paths

    endpoints = {(ep.method, ep.path) for ep in arch.api_endpoints}
    assert ("GET", "/health") in endpoints
    assert ("POST", "/orders") in endpoints
    assert ("GET", "/api/cart") in endpoints
    assert ("POST", "/api/cart") in endpoints

    model_names = {m.name for m in arch.database_models}
    assert {"OrderCreate", "Coupon"}.issubset(model_names)

    assert arch.tests.total_test_files == 2
    assert arch.tests.total_test_cases == 3
    assert "backend/discount_service.py" in arch.tests.untested_source_modules

    ext_categories = {ext.category for ext in arch.extension_points}
    assert "todo_marker" in ext_categories
    assert "feature_extension" in ext_categories
    assert "missing_tests" in ext_categories


def test_repository_analyzer_is_read_only_and_generates_report(tmp_path: Path) -> None:
    repo = _create_sample_ecommerce_repo(tmp_path)
    before_snapshot = {
        p.relative_to(repo): p.read_bytes()
        for p in sorted(repo.rglob("*"))
        if p.is_file()
    }

    report = RepositoryAnalyzer().analyze(repo)

    after_snapshot = {
        p.relative_to(repo): p.read_bytes()
        for p in sorted(repo.rglob("*"))
        if p.is_file()
    }
    assert before_snapshot == after_snapshot
    assert report.report.architecture_style == "Full-Stack Web Application"
    assert report.report.api_surface_count == 4
    assert report.report.data_model_count == 2
    assert len(report.report.task_opportunities) >= 3
    assert "# Repository Architecture Report:" in report.report.markdown_report


def test_api_analyze_endpoint_and_error_handling(tmp_path: Path) -> None:
    repo = _create_sample_ecommerce_repo(tmp_path)
    client = TestClient(app)

    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["status"] == "ok"

    resp = client.post("/api/repositories/analyze", json={"repo_path": str(repo)})
    assert resp.status_code == 200
    body = resp.json()
    assert body["repository_name"] == repo.name
    assert body["report"]["api_surface_count"] == 4

    bad_resp = client.post(
        "/api/repositories/analyze",
        json={"repo_path": str(tmp_path / "does_not_exist")},
    )
    assert bad_resp.status_code == 400


def test_cli_outputs_valid_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = _create_sample_ecommerce_repo(tmp_path)
    exit_code = cli_main([str(repo), "--format", "json"])
    assert exit_code == 0
    captured = capsys.readouterr()
    parsed = json.loads(captured.out)
    assert parsed["repository_name"] == repo.name
    assert parsed["scan"]["total_files"] > 0
