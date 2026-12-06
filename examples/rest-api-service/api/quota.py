"""Pagination and rate-limit helpers."""


def clamp_page_size(size: int, max_size: int = 100) -> int:
    """Clamp requested page size to safe bounds."""
    return max(1, min(size, max_size))


def compute_rate_limit_remaining(limit: int, used: int) -> dict[str, int]:
    """Compute remaining API quota."""
    raise NotImplementedError("Rate limit calculation not implemented")
