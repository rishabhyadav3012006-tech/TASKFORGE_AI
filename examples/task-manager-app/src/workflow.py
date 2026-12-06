"""Task priority and workflow transitions."""


def normalize_title(title: str) -> str:
    """Trim and normalize task title."""
    return " ".join(title.strip().split())


def assign_priority_score(urgency: int, impact: int) -> dict[str, int]:
    """Compute weighted priority score for a task."""
    raise NotImplementedError("Priority scoring not implemented")
