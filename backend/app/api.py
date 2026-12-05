from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app import repositories
from app.models import LoginSession, Role
from app.schemas import ChangeView, Draft, Edit, Identity, Login, Token
from app.security import token_digest
from app.services import auth, changes

router = APIRouter(prefix="/api/v1")
bearer = HTTPBearer(auto_error=False)


def session(request: Request):
    with request.app.state.sessions() as db:
        yield db


DB = Annotated[Session, Depends(session)]
Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]


def identity(db: DB, credentials: Credentials):
    if not credentials:
        raise auth.unauthorized()
    return auth.resolve(db, credentials.credentials)


Actor = Annotated[Identity, Depends(identity)]


def engineer(actor: Actor):
    if actor.role != Role.ENGINEER:
        raise HTTPException(403, "Engineer role required")
    return actor


Engineer = Annotated[Identity, Depends(engineer)]


@router.post("/auth/login", response_model=Token)
def login(payload: Login, request: Request, db: DB, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return auth.login(db, payload, request.app.state.settings.session_minutes)


@router.get("/auth/me", response_model=Identity)
def me(actor: Actor):
    return actor


@router.post("/auth/logout", status_code=204)
def logout(db: DB, credentials: Credentials, actor: Actor):
    db.execute(
        delete(LoginSession).where(
            LoginSession.digest == token_digest(credentials.credentials),
            LoginSession.workspace_id == actor.workspace_id,
        )
    )
    db.commit()


@router.post("/changes", status_code=201, response_model=ChangeView)
def create(payload: Draft, db: DB, actor: Engineer):
    return changes.create(db, actor, payload)


@router.get("/changes", response_model=list[ChangeView])
def list_changes(
    db: DB, actor: Actor, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)
):
    return repositories.changes_page(db, actor.workspace_id, limit, offset)


@router.get("/changes/{change_id}", response_model=ChangeView)
def detail(change_id: UUID, db: DB, actor: Actor):
    return changes.get(db, actor, change_id)


@router.patch("/changes/{change_id}", response_model=ChangeView)
def edit(change_id: UUID, payload: Edit, db: DB, actor: Engineer):
    return changes.edit(db, actor, change_id, payload)
