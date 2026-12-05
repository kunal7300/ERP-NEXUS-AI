import os

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_unavailable_database():
    settings = Settings(database_url="postgresql+psycopg://localhost:1/unavailable")
    response = TestClient(create_app(settings)).get("/api/v1/health")
    assert response.status_code == 503
    assert response.json()["database"] == "disconnected"


@pytest.mark.skipif("TEST_DATABASE_URL" not in os.environ, reason="requires PostgreSQL")
def test_postgres_readiness():
    settings = Settings(database_url=os.environ["TEST_DATABASE_URL"])
    response = TestClient(create_app(settings)).get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected"}
