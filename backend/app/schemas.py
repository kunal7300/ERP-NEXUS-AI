from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints

from app.models import Role, Status


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Requirement = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=16000)
]


class Login(Input):
    email: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=320)]
    password: SecretStr = Field(min_length=1, max_length=512)
    workspace: Title = "acme"


class Identity(BaseModel):
    user_id: UUID
    workspace_id: UUID
    role: Role


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime


class Draft(Input):
    title: Title
    requirement: Requirement
    connection_id: UUID | None = None


class Edit(Input):
    expected_revision: int = Field(ge=1)
    title: Title | None = None
    requirement: Requirement | None = None


class ChangeView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    workspace_id: UUID
    requester_id: UUID
    connection_id: UUID | None
    title: str
    requirement: str
    status: Status
    revision: int
    created_at: datetime
    updated_at: datetime
