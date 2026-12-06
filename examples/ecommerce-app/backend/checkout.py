"""E-commerce checkout API routes."""

from fastapi import FastAPI

app = FastAPI(title="ShopFlow API")


@app.get("/health")
def health() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok"}


@app.post("/checkout")
def checkout(payload: dict):
    # TODO: apply coupon validation before charging
    try:
        return {"status": "confirmed", "total": payload.get("total", 0)}
    except Exception:
        pass
