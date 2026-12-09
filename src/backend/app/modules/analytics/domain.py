from enum import StrEnum


class Outcome(StrEnum):
    APPROVED = "approved"
    REJECTED = "rejected"


def stp_rate(auto_approved: int, finished: int) -> float | None:
    """Share of finished documents that needed no human."""
    return auto_approved / finished if finished else None
