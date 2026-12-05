from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Change


def change_query(workspace_id: UUID):
    return select(Change).where(Change.workspace_id == workspace_id)


def find_change(db: Session, workspace_id: UUID, change_id: UUID, lock=False):
    query = change_query(workspace_id).where(Change.id == change_id)
    return db.scalar(query.with_for_update() if lock else query)


def changes_page(db, workspace_id, limit, offset):
    return db.scalars(
        change_query(workspace_id)
        .order_by(Change.created_at.desc(), Change.id)
        .limit(limit)
        .offset(offset)
    ).all()
