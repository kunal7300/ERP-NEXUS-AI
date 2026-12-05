from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import Approval, Audit, Change, Connection, Simulation, Status
from app.repositories import find_change
from app.schemas import Draft, Edit, Identity

TRANSITIONS = {
    Status.DRAFT: {Status.ANALYZING},
    Status.ANALYZING: {
        Status.ANALYZED,
        Status.ANALYSIS_FAILED,
        Status.NEEDS_CLARIFICATION,
        Status.VALIDATION_FAILED,
    },
    Status.ANALYZED: {Status.SIMULATING},
    Status.SIMULATING: {Status.PENDING_APPROVAL, Status.VALIDATION_FAILED},
    Status.PENDING_APPROVAL: {Status.APPROVED, Status.REJECTED},
    Status.APPROVED: {Status.EXECUTING},
    Status.EXECUTING: {Status.COMPLETED, Status.EXECUTION_FAILED},
    Status.COMPLETED: {Status.ROLLED_BACK},
    Status.ANALYSIS_FAILED: {Status.ANALYZING},
    Status.VALIDATION_FAILED: {Status.ANALYZING},
}
EDITABLE = {
    Status.DRAFT,
    Status.ANALYZED,
    Status.ANALYSIS_FAILED,
    Status.NEEDS_CLARIFICATION,
    Status.VALIDATION_FAILED,
    Status.PENDING_APPROVAL,
    Status.APPROVED,
    Status.REJECTED,
}


def audit(db: Session, actor: Identity, change: Change, event: str, **details) -> None:
    db.add(
        Audit(
            workspace_id=actor.workspace_id,
            actor_id=actor.user_id,
            change_id=change.id,
            event=event,
            details={"revision": change.revision, **details},
        )
    )


def get(db: Session, actor: Identity, change_id: UUID, lock: bool = False) -> Change:
    change = find_change(db, actor.workspace_id, change_id, lock)
    if change is None:
        raise HTTPException(404, "Change request not found")
    return change


def create(db: Session, actor: Identity, draft: Draft) -> Change:
    if draft.connection_id and not db.scalar(
        select(Connection.id).where(
            Connection.id == draft.connection_id, Connection.workspace_id == actor.workspace_id
        )
    ):
        raise HTTPException(404, "Connection not found")
    change = Change(
        workspace_id=actor.workspace_id, requester_id=actor.user_id, **draft.model_dump()
    )
    db.add(change)
    db.flush()
    audit(db, actor, change, "change.created")
    db.commit()
    return change


def check_revision(change: Change, expected: int) -> None:
    if change.revision != expected:
        raise HTTPException(409, "Change revision has advanced")


def transition(
    db: Session, actor: Identity, change_id: UUID, expected_revision: int, target: Status
) -> Change:
    """Called within the operation service's authorized, evidence-checked transaction."""
    change = get(db, actor, change_id, lock=True)
    check_revision(change, expected_revision)
    if target not in TRANSITIONS.get(change.status, ()):
        raise HTTPException(409, f"Cannot transition from {change.status} to {target}")
    previous = change.status
    change.status = target
    audit(db, actor, change, "change.transition", previous=previous, current=target)
    db.flush()
    return change


def edit(db: Session, actor: Identity, change_id: UUID, patch: Edit) -> Change:
    change = get(db, actor, change_id, lock=True)
    check_revision(change, patch.expected_revision)
    fields = patch.model_dump(exclude_unset=True, exclude={"expected_revision"})
    if not fields or any(v is None for v in fields.values()):
        raise HTTPException(422, "Supply a title or requirement with a value")
    if all(getattr(change, k) == v for k, v in fields.items()):
        return change
    if change.status not in EDITABLE:
        raise HTTPException(409, "Change cannot be edited in its current state")
    for model in (Simulation, Approval):
        db.execute(
            update(model)
            .where(
                model.workspace_id == actor.workspace_id,
                model.change_id == change.id,
                model.invalidated_at.is_(None),
            )
            .values(invalidated_at=func.now())
        )
    for key, value in fields.items():
        setattr(change, key, value)
    previous = change.status
    change.revision += 1
    change.status = Status.DRAFT
    audit(db, actor, change, "change.revised", previous=previous, fields=list(fields))
    db.commit()
    return change
