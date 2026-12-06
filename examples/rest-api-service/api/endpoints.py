"""Core REST API endpoints."""

from fastapi import FastAPI

app = FastAPI(title="CoreData REST API")


@app.get("/v1/status")
def service_status() -> dict[str, str]:
    """Return service status."""
    return {"status": "healthy"}


@app.post("/v1/records")
def create_record(payload: dict):
    try:
        return {"ok": True, "total": payload.get("total", 0)}
    except Exception:
        pass
