from uuid import UUID

from pydantic import BaseModel

from app.modules.identity.domain import Role
from app.modules.identity.models import User


class CurrentUser(BaseModel):
    id: UUID
    email: str
    role: Role

    @classmethod
    def from_model(cls, user: User) -> CurrentUser:
        return cls(id=user.id, email=user.email, role=Role(user.role))
