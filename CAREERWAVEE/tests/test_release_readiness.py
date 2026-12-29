"""Offline regression tests for deployability, feature status and auth hardening."""
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

import pytest
from app import app
from routers import auth

@pytest.fixture
def client():
    app.config.update(TESTING=True)
    with auth._rl_lock:
        auth._rl_store.clear()
    with app.test_client() as client:
        yield client

def test_health_and_frontend(client):
    health = client.get("/healthz")
    assert health.status_code == 200
    assert health.json["status"] == "ok"
    assert isinstance(health.json["features"]["cwi_model_loaded"], bool)
    assert client.get("/").status_code == 200
    assert client.get("/survey/STEM").status_code == 200

def test_unavailable_cwi_model_returns_503(client, monkeypatch):
    import app as module
    monkeypatch.setattr(module, "cwi_model", None)
    monkeypatch.delenv("CAREERWAVE_EXPERIMENTAL_ML", raising=False)
    assert client.post("/api/predict-cwi", json={"category": "STEM"}).status_code == 503
    # Deterministic /api/cwi remains available without optional ML model
    det = client.post("/api/cwi", json={
        "career": "Data Scientist",
        "category": "STEM",
        "interest": 80,
        "skill": 75,
        "academics": 85,
        "personality": 80,
        "demand": 75,
    })
    assert det.status_code == 200
    assert det.json["scoring_method"] == "deterministic"

def test_recovery_disabled_without_secure_delivery(client):
    for email in ("existing@example.invalid", "unknown@example.invalid"):
        response = client.post("/api/auth/forgot-password", json={"email": email})
        assert response.status_code == 503
        assert "reset_code" not in response.json
    response = client.post("/api/auth/reset-password", json={})
    assert response.status_code == 503

def test_client_cannot_bypass_rate_limit(client):
    for _ in range(10):
        response = client.post("/api/auth/login", json={}, headers={"X-Bypass-Rate-Limit": "True"})
        assert response.status_code == 400
    response = client.post("/api/auth/login", json={}, headers={"X-Bypass-Rate-Limit": "True"})
    assert response.status_code == 429

def test_bcrypt_input_lengths():
    assert auth._validate_password("ValidPassword123!") is None
    assert auth._validate_password("A1!" + "x" * 72) is not None
    assert auth._validate_password("A1!" + "é" * 40) is not None
