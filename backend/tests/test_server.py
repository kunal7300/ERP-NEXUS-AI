"""Exercise the normal ASGI server entry point against a provisioned PostgreSQL."""

import os
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest


@pytest.mark.skipif("TEST_DATABASE_URL" not in os.environ, reason="requires PostgreSQL")
def test_http_readiness(free_tcp_port_factory):
    port = free_tcp_port_factory()
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)],
        env={**os.environ, "DATABASE_URL": os.environ["TEST_DATABASE_URL"]},
        cwd=Path(__file__).resolve().parents[1],
    )
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            assert process.poll() is None, "Uvicorn exited during startup"
            try:
                result = httpx.get(f"http://127.0.0.1:{port}/api/v1/health", trust_env=False)
            except httpx.ConnectError:
                time.sleep(0.1)
                continue
            assert result.status_code == 200
            assert result.json()["database"] == "connected"
            return
        pytest.fail("Server did not become ready")
    finally:
        process.terminate()
        process.wait(timeout=10)
