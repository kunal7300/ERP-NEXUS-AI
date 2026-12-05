"""Run with python -m scripts.seed_demo inside the development backend."""

import secrets

from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Member, Role, User, Workspace
from app.security import hash_password


def seed(db, environment):
    if environment != "development":
        raise ValueError("Demo seeding requires APP_ENV=development")
    db.execute(text("SELECT pg_advisory_xact_lock(51827433)"))
    workspace = db.scalar(select(Workspace).where(Workspace.slug == "acme"))
    if workspace is None:
        workspace = Workspace(slug="acme", name="Acme Industries")
        db.add(workspace)
        db.flush()
    credentials = {}
    for role in Role:
        email = f"{role.value}@acme.example"
        user = db.scalar(select(User).where(User.email == email))
        if user is not None:
            member = db.scalar(
                select(Member).where(Member.user_id == user.id, Member.workspace_id == workspace.id)
            )
            if not member or member.role != role:
                raise ValueError("Existing demo identity has a conflicting membership")
            continue
        password = secrets.token_urlsafe(24)
        user = User(email=email, password_hash=hash_password(password))
        db.add(user)
        db.flush()
        db.add(Member(workspace_id=workspace.id, user_id=user.id, role=role))
        credentials[email] = password
    db.commit()
    return credentials


if __name__ == "__main__":
    settings = Settings()
    with Session(create_engine(settings.database_url)) as db:
        accounts = seed(db, settings.app_env)
    for email, password in accounts.items():
        print(email, password)
    if not accounts:
        print("Demo accounts already exist.")
