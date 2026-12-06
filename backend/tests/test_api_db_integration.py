"""Comprehensive tests for Phase 9 API & Database Integration."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.database import Base, get_db
from app.main import app


@pytest.fixture()
def isolated_client(tmp_path: Path) -> TestClient:
    """Provide a TestClient backed by a fresh isolated SQLite database."""
    db_file = tmp_path / "test_taskforge.db"
    engine = create_engine(
        f"sqlite:///{db_file}", connect_args={"check_same_thread": False}
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def _create_repo(root: Path) -> Path:
    backend = root / "backend"
    backend.mkdir(parents=True)
    (backend / "__init__.py").write_text("", encoding="utf-8")
    (backend / "pricing.py").write_text(
        '"""Pricing helpers."""\n\n\n'
        "def calculate_discount(total: float, percent: float) -> float:\n"
        '    """Calculate discounted total."""\n'
        '    raise NotImplementedError("Pending")\n',
        encoding="utf-8",
    )
    return root


def test_auth_and_authorization_isolation(
    isolated_client: TestClient, tmp_path: Path
) -> None:
    # 1. Register user A & user B
    reg_a = isolated_client.post(
        "/api/auth/register",
        json={
            "email": "alice@example.com",
            "full_name": "Alice",
            "password": "StrongPassword123!",
        },
    )
    assert reg_a.status_code == 201
    token_a = reg_a.json()["access_token"]

    login_a = isolated_client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert login_a.status_code == 200

    me_resp = isolated_client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {token_a}"}
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "alice@example.com"

    # Unauthenticated /me fails with 401
    assert isolated_client.get("/api/auth/me").status_code == 401

    reg_b = isolated_client.post(
        "/api/auth/register",
        json={
            "email": "bob@example.com",
            "full_name": "Bob",
            "password": "StrongPassword123!",
        },
    )
    token_b = reg_b.json()["access_token"]

    # Alice analyzes a private repo
    repo = _create_repo(tmp_path / "alice_repo")
    ana = isolated_client.post(
        "/api/repositories/analyze",
        json={"repo_path": str(repo)},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert ana.status_code == 200
    repo_id = ana.json()["repository_id"]
    assert repo_id.startswith("repo_")

    # Bob cannot read Alice's repository report (403)
    forbidden = isolated_client.get(
        f"/api/repositories/{repo_id}/report",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert forbidden.status_code == 403

    # Alice can read her own report
    ok_rep = isolated_client.get(
        f"/api/repositories/{repo_id}/report",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert ok_rep.status_code == 200


def test_full_persisted_pipeline_routes_and_analytics(
    isolated_client: TestClient, tmp_path: Path
) -> None:
    repo = _create_repo(tmp_path / "shop_repo")

    ana = isolated_client.post("/api/repositories/analyze", json={"repo_path": str(repo)})
    assert ana.status_code == 200
    repo_id = ana.json()["repository_id"]

    rep = isolated_client.get(f"/api/repositories/{repo_id}/report")
    assert rep.status_code == 200
    assert rep.json()["repository_name"] == "shop_repo"

    gen = isolated_client.post(
        "/api/tasks/generate",
        json={"repo_path": str(repo), "count": 1},
    )
    assert gen.status_code == 200
    assert gen.json()["total_generated"] == 1
    task_id = gen.json()["tasks"][0]["task_id"]

    listed = isolated_client.get("/api/tasks")
    assert listed.status_code == 200
    assert any(t["task_id"] == task_id for t in listed.json())

    single = isolated_client.get(f"/api/tasks/{task_id}")
    assert single.status_code == 200
    assert single.json()["task_id"] == task_id

    sol = isolated_client.post(f"/api/tasks/{task_id}/reference-solution")
    assert sol.status_code == 200
    assert sol.json()["accepted"] is True

    tests_resp = isolated_client.post(f"/api/tasks/{task_id}/generate-tests")
    assert tests_resp.status_code == 200
    assert tests_resp.json()["coverage_report"]["requirement_coverage_pct"] == 100.0

    val = isolated_client.post(f"/api/tasks/{task_id}/validate")
    assert val.status_code == 200
    assert val.json()["status"] == "Passed"

    results = isolated_client.get(f"/api/tasks/{task_id}/results")
    assert results.status_code == 200
    assert len(results.json()["validations"]) == 1

    overview = isolated_client.get("/api/analytics/overview")
    assert overview.status_code == 200
    ov_data = overview.json()
    assert ov_data["total_repositories"] == 1
    assert ov_data["total_tasks"] == 1
    assert ov_data["validated_tasks"] == 1
    assert ov_data["reference_solution_success_rate_pct"] == 100.0

    diversity = isolated_client.get("/api/analytics/diversity")
    assert diversity.status_code == 200
    assert diversity.json()["reliability"]["has_execution_evidence"] is True

    history = isolated_client.get("/api/executions/history")
    assert history.status_code == 200
    assert len(history.json()) == 1


def test_zip_upload_endpoint_valid_and_invalid(isolated_client: TestClient) -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("sample/app.py", "def hello():\n    return 'world'\n")
    buf.seek(0)

    resp = isolated_client.post(
        "/api/repositories/upload",
        files={"file": ("sample.zip", buf, "application/zip")},
    )
    assert resp.status_code == 200
    assert resp.json()["scan"]["total_files"] == 1

    bad = isolated_client.post(
        "/api/repositories/upload",
        files={"file": ("not_a_zip.txt", b"hello", "text/plain")},
    )
    assert bad.status_code == 400
