from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.business_logic import money
from app.main import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "erp.sqlite")) as client:
        yield client


def snapshot(client):
    response = client.post("/sandbox/snapshots")
    assert response.status_code == 201
    return "/sandbox/" + response.json()["id"]


CHANGE = {
    "category": "machinery",
    "rate": "18",
    "effective_date": "2027-01-10",
    "expected_version": 1,
}


def test_discovery(client):
    assert client.get("/health").json()["company"] == "Acme Industries"
    modules = client.get("/modules").json()
    assert len(modules) == 6
    ids = {m["id"] for m in modules}
    for module in modules:
        assert client.get("/modules/" + module["id"]).json() == module
        assert client.get("/config/" + module["id"]).json()["configuration"]
    for edge in client.get("/dependencies").json():
        assert {edge["source"], edge["target"]} <= ids
        assert edge["evidence_id"] and edge["discovery_source"]
    assert client.get("/modules/absent").status_code == 404
    assert client.get("/config/absent").status_code == 404
    assert client.post(f"/sandbox/{uuid4()}/validate").status_code == 404


def test_isolation_restore_scope_and_history(client):
    config = client.get("/config/tax").json()
    transactions = client.get("/transactions").json()
    first, other = snapshot(client), snapshot(client)
    before = client.post(other + "/validate").json()
    assert before["projected_orders"][0]["total"] == "11200.00"
    assert client.post(first + "/changes", json=CHANGE).json()["version"] == 2
    after = client.post(first + "/validate").json()
    assert after["passed"] and all(after["checks"].values())
    assert after["projected_orders"][0] == {
        "id": "SO-201",
        "subtotal": "10000.00",
        "tax": "1800.00",
        "total": "11800.00",
    }
    assert after["projected_orders"][1] == before["projected_orders"][1]
    assert (
        after["posted_report"]
        == transactions["posted_report"]
        == {"subtotal": "5149.85", "tax": "607.49", "total": "5757.34"}
    )
    assert client.post(other + "/validate").json() == before
    assert client.get("/config/tax").json() == config
    assert client.get("/transactions").json() == transactions
    assert client.post(first + "/restore").json()["version"] == 3
    assert client.post(first + "/validate").json() == {**before, "version": 3}


@pytest.mark.parametrize(
    "override,code",
    [
        ({"rate": "-1"}, 422),
        ({"rate": "101"}, 422),
        ({"rate": "1.001"}, 422),
        ({"category": "missing"}, 422),
        ({"effective_date": "2025-12-16"}, 422),
        ({"expected_version": 7}, 409),
        ({"module": "invoices"}, 422),
        ({"unexpected": True}, 422),
    ],
)
def test_invalid_changes_are_atomic(client, override, code):
    url = snapshot(client)
    before = client.post(url + "/validate").json()
    assert client.post(url + "/changes", json={**CHANGE, **override}).status_code == code
    assert client.post(url + "/validate").json() == before


def test_future_effective_date_and_zero_rate(client):
    url = snapshot(client)
    assert client.post(
        url + "/changes", json={**CHANGE, "rate": "0", "effective_date": "2027-01-11"}
    ).is_success
    assert client.post(url + "/validate").json()["projected_orders"][0]["tax"] == "1200.00"
    assert client.post(
        url + "/changes", json={**CHANGE, "rate": "0", "expected_version": 2}
    ).is_success
    assert client.post(url + "/validate").json()["projected_orders"][0]["tax"] == "0.00"
    assert money(Decimal("1.005")) == "1.01"


def test_concurrent_writes_and_restart(tmp_path):
    path = tmp_path / "durable.sqlite"
    with TestClient(create_app(path)) as client:
        url = snapshot(client)
        with ThreadPoolExecutor(2) as pool:
            codes = list(
                pool.map(lambda _: client.post(url + "/changes", json=CHANGE).status_code, range(2))
            )
        assert sorted(codes) == [200, 409]
    with TestClient(create_app(path)) as restarted:
        result = restarted.post(url + "/validate").json()
        assert result["version"] == 2
        assert result["projected_orders"][0]["total"] == "11800.00"


def test_validation_detects_missing_posting_and_orphan_payment():
    from app.business_logic import validate
    from app.seed import baseline_state

    state = baseline_state()
    state["transactions"]["ledger"].clear()
    state["transactions"]["payments"].append({"invoice": "missing", "amount": "1.00"})
    result = validate(state, baseline_state())
    assert not result["passed"]
    assert not result["checks"]["ledger_balanced"]
    assert not result["checks"]["payments_reconciled"]
