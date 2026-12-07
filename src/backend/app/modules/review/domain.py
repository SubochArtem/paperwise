from enum import StrEnum

# Auto-approvals go through review like manual ones, so approved data always lives in one place.
SYSTEM_APPROVER = "system"


class ReviewStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
