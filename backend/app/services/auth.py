import secrets
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import select

from app.models import LoginSession, Member, User, Workspace
from app.schemas import Identity, Token
from app.security import hash_password, token_digest, verify_password

DUMMY_HASH = hash_password(secrets.token_urlsafe(32))


def unauthorized():
    return HTTPException(
        401, "Invalid or expired credentials", headers={"WWW-Authenticate": "Bearer"}
    )


def login(db, credentials, lifetime):
    record = db.execute(
        select(User, Member)
        .join(Member, Member.user_id == User.id)
        .join(Workspace, Workspace.id == Member.workspace_id)
        .where(User.email == credentials.email.lower(), Workspace.slug == credentials.workspace)
    ).first()
    valid = verify_password(
        credentials.password.get_secret_value(), record[0].password_hash if record else DUMMY_HASH
    )
    if not valid or not record:
        raise unauthorized()
    user, member = record
    token = secrets.token_urlsafe(32)
    expires = datetime.now(UTC) + timedelta(minutes=lifetime)
    db.add(
        LoginSession(
            workspace_id=member.workspace_id,
            user_id=user.id,
            digest=token_digest(token),
            expires_at=expires,
        )
    )
    db.commit()
    return Token(access_token=token, expires_at=expires)


def resolve(db, token):
    member = db.scalar(
        select(Member)
        .join(
            LoginSession,
            (LoginSession.workspace_id == Member.workspace_id)
            & (LoginSession.user_id == Member.user_id),
        )
        .where(
            LoginSession.digest == token_digest(token), LoginSession.expires_at > datetime.now(UTC)
        )
    )
    if not member:
        raise unauthorized()
    return Identity(user_id=member.user_id, workspace_id=member.workspace_id, role=member.role)
