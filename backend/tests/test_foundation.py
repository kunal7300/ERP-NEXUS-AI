import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select, text, update
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import Settings
from app.main import create_app
from app.models import (
    Approval,
    Audit,
    Change,
    Connection,
    LoginSession,
    Member,
    Role,
    Simulation,
    Snapshot,
    Status,
    User,
    Workspace,
)
from app.schemas import Identity
from app.services.changes import transition
from scripts.seed_demo import seed


@pytest.fixture(scope="module")
def environment():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("requires PostgreSQL with permission to create a temporary schema")
    schema = "phase_test_" + uuid4().hex
    admin = create_engine(url)
    with admin.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA {schema}"))
    isolated = (
        make_url(url)
        .update_query_dict({"options": f"-csearch_path={schema}"})
        .render_as_string(hide_password=False)
    )
    engine = create_engine(isolated)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    try:
        with engine.begin() as conn:
            config.attributes["connection"] = conn
            command.upgrade(config, "head")
            command.downgrade(config, "base")
            assert inspect(conn).get_table_names() == ["alembic_version"]
            command.upgrade(config, "head")
            command.check(config)
        with Session(engine) as db:
            credentials = seed(db, "development")
            assert seed(db, "development") == {}
            with pytest.raises(ValueError):
                seed(db, "production")
            user = db.scalar(select(User).where(User.email == "engineer@acme.example"))
            other = Workspace(slug="other", name="Other")
            db.add(other)
            db.flush()
            db.add(Member(workspace_id=other.id, user_id=user.id, role=Role.ENGINEER))
            db.commit()
        with TestClient(create_app(Settings(database_url=isolated))) as client:
            yield client, engine, credentials
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(text(f"DROP SCHEMA {schema} CASCADE"))
        admin.dispose()


def login(env, role="engineer", workspace="acme"):
    client, _, passwords = env
    email = f"{role}@acme.example"
    result = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": passwords[email], "workspace": workspace},
    )
    assert result.status_code == 200
    return {"Authorization": "Bearer " + result.json()["access_token"]}


def create(env, headers):
    response = env[0].post(
        "/api/v1/changes",
        headers=headers,
        json={"title": "Revise tax", "requirement": "Raise the machinery rate."},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_authentication(environment):
    client, engine, _ = environment
    assert client.get("/api/v1/changes").status_code == 401
    assert (
        client.post("/api/v1/auth/login", json={"email": "a@b", "password": "wrong"}).status_code
        == 401
    )
    headers = login(environment)
    assert client.get("/api/v1/auth/me", headers=headers).json()["role"] == "engineer"
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    headers = login(environment)
    from app.security import token_digest

    raw = headers["Authorization"].split()[1]
    with Session(engine) as db:
        token = db.scalar(select(LoginSession).where(LoginSession.digest == token_digest(raw)))
        assert token.digest != raw
        token.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


@pytest.mark.parametrize("role", ["viewer", "approver", "admin"])
def test_read_only_drafts(environment, role):
    headers = login(environment, role)
    client = environment[0]
    assert client.get("/api/v1/changes", headers=headers).status_code == 200
    assert (
        client.post(
            "/api/v1/changes", headers=headers, json={"title": "x", "requirement": "y"}
        ).status_code
        == 403
    )
    assert (
        client.patch(
            "/api/v1/changes/" + str(uuid4()),
            headers=headers,
            json={"title": "x", "expected_revision": 1},
        ).status_code
        == 403
    )


def test_persistence_isolation_and_payload(environment):
    client, engine, _ = environment
    first, other = login(environment), login(environment, workspace="other")
    row = create(environment, first)
    path = "/api/v1/changes/" + row["id"]
    assert client.get(path, headers=first).json() == row
    assert client.get(path, headers=other).status_code == 404
    assert (
        client.patch(
            path, headers=other, json={"expected_revision": 1, "title": "Wrong tenant"}
        ).status_code
        == 404
    )
    assert row["id"] not in [i["id"] for i in client.get("/api/v1/changes", headers=other).json()]
    assert (
        client.patch(
            path, headers=first, json={"expected_revision": 1, "status": "APPROVED"}
        ).status_code
        == 422
    )
    assert (
        client.patch(
            path, headers=first, json={"expected_revision": 1, "title": row["title"]}
        ).json()["revision"]
        == 1
    )
    other_id = client.get("/api/v1/auth/me", headers=other).json()["workspace_id"]
    with Session(engine) as db:
        connection = Connection(
            workspace_id=other_id, name="demo", provider="mock", base_url="http://mock-erp:8001"
        )
        db.add(connection)
        db.commit()
        connection_id = connection.id
        with pytest.raises(IntegrityError):
            db.execute(
                update(Change).where(Change.id == row["id"]).values(connection_id=connection_id)
            )
        db.rollback()
        assert db.get(Change, row["id"]).title == row["title"]
    assert (
        client.post(
            "/api/v1/changes",
            headers=first,
            json={"title": "x", "requirement": "y", "connection_id": str(connection_id)},
        ).status_code
        == 404
    )


def test_revision_invalidates_evidence(environment):
    client, engine, _ = environment
    headers = login(environment)
    row = create(environment, headers)
    path = "/api/v1/changes/" + row["id"]
    actor = Identity(**client.get("/api/v1/auth/me", headers=headers).json())
    ids = {"workspace_id": actor.workspace_id, "change_id": row["id"], "revision": 1}
    with Session(engine) as db:
        with pytest.raises(HTTPException) as failure:
            transition(db, actor, row["id"], 1, Status.COMPLETED)
        assert failure.value.status_code == 409
        for state in [
            Status.ANALYZING,
            Status.ANALYZED,
            Status.SIMULATING,
            Status.PENDING_APPROVAL,
            Status.APPROVED,
        ]:
            transition(db, actor, row["id"], 1, state)
        snapshot = Snapshot(**ids, configuration_version=1, configuration={})
        db.add(snapshot)
        db.flush()
        simulation = Simulation(**ids, snapshot_id=snapshot.id, result={"passed": True})
        db.add(simulation)
        db.flush()
        reviewer = db.scalar(select(User).where(User.email == "approver@acme.example"))
        approval = Approval(
            **ids,
            simulation_id=simulation.id,
            reviewer_id=reviewer.id,
            plan_hash="demo",
            configuration_version=1,
            decision="approved",
        )
        db.add(approval)
        db.commit()
        aid, sid = approval.id, simulation.id
    result = client.patch(
        path,
        headers=headers,
        json={"expected_revision": 1, "requirement": "Lower the machinery rate."},
    )
    assert result.status_code == 200
    assert (result.json()["revision"], result.json()["status"]) == (2, "DRAFT")
    assert (
        client.patch(
            path, headers=headers, json={"expected_revision": 1, "title": "stale"}
        ).status_code
        == 409
    )
    with Session(engine) as db:
        assert db.get(Approval, aid).invalidated_at
        assert db.get(Simulation, sid).invalidated_at
        assert (
            db.scalar(
                select(Audit).where(Audit.change_id == row["id"], Audit.event == "change.revised")
            ).details["revision"]
            == 2
        )


@pytest.mark.parametrize(
    "path",
    [
        ["ANALYZING", "ANALYSIS_FAILED", "ANALYZING", "NEEDS_CLARIFICATION"],
        ["ANALYZING", "ANALYZED", "SIMULATING", "VALIDATION_FAILED"],
        ["ANALYZING", "ANALYZED", "SIMULATING", "PENDING_APPROVAL", "REJECTED"],
        [
            "ANALYZING",
            "ANALYZED",
            "SIMULATING",
            "PENDING_APPROVAL",
            "APPROVED",
            "EXECUTING",
            "EXECUTION_FAILED",
        ],
        [
            "ANALYZING",
            "ANALYZED",
            "SIMULATING",
            "PENDING_APPROVAL",
            "APPROVED",
            "EXECUTING",
            "COMPLETED",
            "ROLLED_BACK",
        ],
    ],
)
def test_lifecycle(environment, path):
    client, engine, _ = environment
    headers = login(environment)
    row = create(environment, headers)
    actor = Identity(**client.get("/api/v1/auth/me", headers=headers).json())
    with Session(engine) as db:
        for state in path:
            transition(db, actor, row["id"], 1, Status(state))
        db.commit()
    assert client.get("/api/v1/changes/" + row["id"], headers=headers).json()["status"] == path[-1]


def test_competing_edits(environment):
    from concurrent.futures import ThreadPoolExecutor

    headers = login(environment)
    row = create(environment, headers)
    client = environment[0]
    path = "/api/v1/changes/" + row["id"]

    def submit(title):
        return client.patch(
            path, headers=headers, json={"expected_revision": 1, "title": title}
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(submit, ["First edit", "Concurrent edit"])) == [200, 409]
    assert client.get(path, headers=headers).json()["revision"] == 2


def test_validation_redacts_login_fields(environment):
    sample = "overlong-password-" * 50
    response = environment[0].post(
        "/api/v1/auth/login", json={"email": "test@acme.example", "password": sample}
    )
    assert response.status_code == 422
    assert sample not in response.text
