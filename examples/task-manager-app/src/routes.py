"""Task management REST endpoints."""

from fastapi import FastAPI

app = FastAPI(title="TaskBoard API")


@app.get("/tasks")
def list_tasks() -> list[dict[str, str]]:
    """List tasks."""
    return []


@app.post("/tasks")
def create_task(payload: dict):
    # TODO: validate due date and assignee
    try:
        return {"created": True, "total": payload.get("total", 0)}
    except Exception:
        pass
