"""API smoke tests via FastAPI TestClient (exercises the full app incl. lifespan)."""
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:   # triggers lifespan (seed, graph, ingestion)
        yield c


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_risk(client):
    r = client.get("/api/risk")
    assert r.status_code == 200
    body = r.json()
    assert body["affected_corridor"] == "Strait of Hormuz"
    assert body["risk_score"] >= 80
    assert len(body["evidence"]) >= 1


def test_twin(client):
    r = client.get("/api/twin")
    assert r.status_code == 200
    body = r.json()
    assert len(body["nodes"]) >= 6 and len(body["routes"]) == 4
    assert any(n["is_risk"] for n in body["nodes"])


def test_scenario_parity(client):
    r = client.post("/api/scenario", json={"severity": 62, "duration": 14})
    assert r.status_code == 200
    body = r.json()
    assert body["coverage_days"] == 8
    assert body["price_impact_pct"] == 24
    assert body["confidence_pct"] == 82


def test_procurement_ranked(client):
    r = client.get("/api/procurement")
    assert r.status_code == 200
    body = r.json()
    assert body[0]["route"].startswith("West Africa")


def test_reserve(client):
    r = client.post("/api/reserve", json={"severity": 62, "duration": 14})
    assert r.status_code == 200
    assert r.json()["coverage_days"] == 8


def test_brief(client):
    r = client.post("/api/brief", json={"severity": 62, "duration": 14})
    assert r.status_code == 200
    assert r.json()["human_approval_required"] is True


def test_agents_run(client):
    r = client.post("/api/agents/run", json={"severity": 62, "duration": 14})
    assert r.status_code == 200
    assert len(r.json()["agent_runs"]) == 8


def test_metrics_endpoint(client):
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "energy_request_seconds" in r.text


# --- Auth & RBAC ---

def _token(client, username, password):
    r = client.post("/api/auth/login", data={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_login_and_me(client):
    tok = _token(client, "analyst", "analyst123")
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 200 and r.json()["role"] == "analyst"


def test_login_bad_password(client):
    r = client.post("/api/auth/login", data={"username": "analyst", "password": "wrong"})
    assert r.status_code == 401


def test_approval_requires_approver_role(client):
    # analyst cannot approve
    tok = _token(client, "analyst", "analyst123")
    # ensure at least one recommendation exists
    client.post("/api/agents/run", json={"severity": 62, "duration": 14})
    recs = client.get("/api/recommendations").json()["recommendations"]
    rec_id = recs[0]["id"]
    r = client.post(f"/api/recommendations/{rec_id}/approve", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 403

    # approver can
    tok2 = _token(client, "approver", "approver123")
    r2 = client.post(f"/api/recommendations/{rec_id}/approve", headers={"Authorization": f"Bearer {tok2}"})
    assert r2.status_code == 200 and r2.json()["approved"] is True


def test_audit_requires_auth(client):
    r = client.post("/api/audit", json={"action": "note", "message": "hi"})
    assert r.status_code == 401
