"""Comprehensive tests for Phase 2 Intelligent Coding Opportunity Detection."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.cli import main as cli_main
from app.main import app
from app.services.opportunity_detector import OpportunityDetector


def _create_rich_repo(root: Path) -> Path:
    """Create a repository fixture containing all 8 opportunity categories."""
    backend = root / "backend"
    backend.mkdir(parents=True)
    (backend / "requirements.txt").write_text("fastapi\nsqlalchemy\nrequests\n", encoding="utf-8")

    (backend / "models.py").write_text(
        """
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    pass

class Invoice(Base):
    __tablename__ = "invoices"
    id: Mapped[int] = mapped_column(primary_key=True)
    amount: Mapped[float]
""".strip(),
        encoding="utf-8",
    )

    (backend / "api.py").write_text(
        """
from fastapi import FastAPI
import requests

app = FastAPI()

@app.post("/checkout")
def checkout(payload: dict):
    # TODO: validate coupon expiration date
    try:
        return {"status": "ok", "total": payload.get("total", 0)}
    except Exception:
        pass

@app.get("/sync-prices")
async def sync_prices(items: list[str], db=None):
    resp = requests.get("https://example.com/prices")
    results = []
    for item in items:
        results.append(db.query(item))
    return {"data": resp.text, "results": results}
""".strip(),
        encoding="utf-8",
    )

    (backend / "pricing.py").write_text(
        """
def apply_coupon(total: float, code: str) -> float:
    raise NotImplementedError("Coupon engine pending")

def format_price_a(amount: float, currency: str) -> str:
    cleaned = round(amount, 2)
    prefix = currency.upper()
    label = f"{prefix} {cleaned}"
    return label.strip()

def format_price_b(value: float, unit: str) -> str:
    rounded = round(value, 2)
    code = unit.upper()
    text = f"{code} {rounded}"
    return text.strip()

def evaluate_rules(a: int, b: int, c: int, d: int) -> int:
    score = 0
    if a > 0:
        score += 1
    if b > 0:
        score += 1
    if c > 0:
        score += 1
    if d > 0:
        score += 1
    if a > 10:
        score += 2
    if b > 10:
        score += 2
    if c > 10:
        score += 2
    if d > 10:
        score += 2
    return score
""".strip(),
        encoding="utf-8",
    )

    # Frontend Next.js API route with missing validation & try/catch
    frontend_api = root / "frontend" / "app" / "api" / "coupons"
    frontend_api.mkdir(parents=True)
    (frontend_api / "route.ts").write_text(
        """
export async function POST(req: Request) {
  const body = await req.json();
  for (const id of body.ids) {
    await fetch(`/api/items/${id}`);
  }
  return Response.json({ ok: true });
}
""".strip(),
        encoding="utf-8",
    )

    return root


def test_opportunity_detector_covers_all_eight_categories(tmp_path: Path) -> None:
    repo = _create_rich_repo(tmp_path)
    report = OpportunityDetector().detect_from_path(repo)

    categories = set(report.category_breakdown.keys())
    expected_categories = {
        "missing_functionality",
        "incomplete_implementation",
        "potential_improvement",
        "repeated_pattern",
        "error_handling_gap",
        "missing_validation",
        "performance_opportunity",
        "missing_test_coverage",
    }
    assert expected_categories.issubset(categories)
    assert report.total_opportunities == len(report.opportunities)

    for opp in report.opportunities:
        assert opp.opportunity_id.startswith("opp_")
        assert len(opp.affected_files) >= 1
        assert 1 <= opp.estimated_complexity.score <= 10
        assert opp.expected_behavior


def test_opportunity_detector_is_deterministic(tmp_path: Path) -> None:
    repo = _create_rich_repo(tmp_path)
    detector = OpportunityDetector()
    first = detector.detect_from_path(repo)
    second = detector.detect_from_path(repo)

    assert [o.opportunity_id for o in first.opportunities] == [
        o.opportunity_id for o in second.opportunities
    ]
    assert first.category_breakdown == second.category_breakdown


def test_opportunities_api_endpoint_and_cli(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _create_rich_repo(tmp_path)
    client = TestClient(app)

    resp = client.post("/api/opportunities/detect", json={"repo_path": str(repo)})
    assert resp.status_code == 200
    data = resp.json()
    assert data["repository_name"] == repo.name
    assert data["total_opportunities"] >= 8

    bad_resp = client.post(
        "/api/opportunities/detect",
        json={"repo_path": str(tmp_path / "missing")},
    )
    assert bad_resp.status_code == 400

    exit_code = cli_main([str(repo), "--opportunities"])
    assert exit_code == 0
    out = json.loads(capsys.readouterr().out)
    assert out["total_opportunities"] == data["total_opportunities"]
