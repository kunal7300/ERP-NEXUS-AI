from datetime import datetime
from enum import StrEnum
from typing import ClassVar
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum, ForeignKey, ForeignKeyConstraint, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column


class Role(StrEnum):
    VIEWER = "viewer"
    ENGINEER = "engineer"
    APPROVER = "approver"
    ADMIN = "admin"


class Status(StrEnum):
    DRAFT = "DRAFT"
    ANALYZING = "ANALYZING"
    ANALYZED = "ANALYZED"
    SIMULATING = "SIMULATING"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    ROLLED_BACK = "ROLLED_BACK"
    ANALYSIS_FAILED = "ANALYSIS_FAILED"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"
    REJECTED = "REJECTED"
    EXECUTION_FAILED = "EXECUTION_FAILED"


class Base(DeclarativeBase):
    type_annotation_map: ClassVar[dict] = {dict: JSONB, datetime: DateTime(timezone=True)}


class Record(Base):
    __abstract__ = True
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


def owned_ref(column: str, table: str):
    return ForeignKeyConstraint(["workspace_id", column], [f"{table}.workspace_id", f"{table}.id"])


class Owned(Record):
    __abstract__ = True
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"), index=True)

    @declared_attr.directive
    def __table_args__(cls):
        return (UniqueConstraint("workspace_id", "id"),)


class User(Record):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]


class Workspace(Record):
    __tablename__ = "workspaces"
    slug: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]


class Member(Owned):
    __tablename__ = "workspace_members"
    __table_args__ = (UniqueConstraint("workspace_id", "user_id"),)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[Role] = mapped_column(Enum(Role, native_enum=False, create_constraint=True))


def member_ref(column):
    return ForeignKeyConstraint(
        ["workspace_id", column], ["workspace_members.workspace_id", "workspace_members.user_id"]
    )


class LoginSession(Owned):
    __tablename__ = "login_sessions"
    __table_args__ = (member_ref("user_id"),)
    user_id: Mapped[UUID]
    digest: Mapped[str] = mapped_column(unique=True)
    expires_at: Mapped[datetime] = mapped_column(index=True)


class Connection(Owned):
    __tablename__ = "erp_connections"
    name: Mapped[str]
    provider: Mapped[str]
    base_url: Mapped[str]


class Module(Owned):
    __tablename__ = "erp_modules"
    __table_args__ = (
        owned_ref("connection_id", "erp_connections"),
        UniqueConstraint("workspace_id", "connection_id", "id"),
        UniqueConstraint("connection_id", "external_id"),
    )
    connection_id: Mapped[UUID]
    external_id: Mapped[str]
    name: Mapped[str]
    configuration: Mapped[dict]


class Dependency(Owned):
    __tablename__ = "module_dependencies"
    __table_args__ = tuple(
        ForeignKeyConstraint(
            ["workspace_id", "connection_id", col],
            ["erp_modules.workspace_id", "erp_modules.connection_id", "erp_modules.id"],
        )
        for col in ("source_id", "target_id")
    )
    connection_id: Mapped[UUID]
    source_id: Mapped[UUID] = mapped_column(index=True)
    target_id: Mapped[UUID] = mapped_column(index=True)
    evidence: Mapped[dict]


class Change(Owned):
    __tablename__ = "change_requests"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id"),
        member_ref("requester_id"),
        owned_ref("connection_id", "erp_connections"),
    )
    requester_id: Mapped[UUID]
    connection_id: Mapped[UUID | None]
    title: Mapped[str]
    requirement: Mapped[str]
    revision: Mapped[int] = mapped_column(default=1)
    status: Mapped[Status] = mapped_column(
        Enum(Status, native_enum=False, create_constraint=True), default=Status.DRAFT
    )
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class Evidence(Owned):
    __abstract__ = True
    change_id: Mapped[UUID] = mapped_column(index=True)
    revision: Mapped[int]

    @declared_attr.directive
    def __table_args__(cls):
        return (owned_ref("change_id", "change_requests"), UniqueConstraint("workspace_id", "id"))


class Analysis(Evidence):
    __tablename__ = "analysis_results"
    result: Mapped[dict]


class Snapshot(Evidence):
    __tablename__ = "snapshots"
    configuration: Mapped[dict]
    configuration_version: Mapped[int]


class Simulation(Evidence):
    __tablename__ = "simulations"
    __table_args__ = (
        owned_ref("change_id", "change_requests"),
        owned_ref("snapshot_id", "snapshots"),
        UniqueConstraint("workspace_id", "id"),
    )
    snapshot_id: Mapped[UUID]
    result: Mapped[dict]
    invalidated_at: Mapped[datetime | None]


class Approval(Evidence):
    __tablename__ = "approvals"
    __table_args__ = (
        owned_ref("change_id", "change_requests"),
        owned_ref("simulation_id", "simulations"),
        member_ref("reviewer_id"),
        UniqueConstraint("workspace_id", "id"),
    )
    simulation_id: Mapped[UUID]
    reviewer_id: Mapped[UUID]
    plan_hash: Mapped[str]
    configuration_version: Mapped[int]
    decision: Mapped[str]
    invalidated_at: Mapped[datetime | None]


class Execution(Evidence):
    __tablename__ = "executions"
    __table_args__ = (
        owned_ref("change_id", "change_requests"),
        owned_ref("approval_id", "approvals"),
        UniqueConstraint("workspace_id", "idempotency_key"),
    )
    approval_id: Mapped[UUID]
    idempotency_key: Mapped[str]
    result: Mapped[dict]


class Audit(Owned):
    __tablename__ = "audit_logs"
    __table_args__ = (member_ref("actor_id"), owned_ref("change_id", "change_requests"))
    actor_id: Mapped[UUID]
    change_id: Mapped[UUID | None] = mapped_column(index=True)
    event: Mapped[str]
    details: Mapped[dict]
