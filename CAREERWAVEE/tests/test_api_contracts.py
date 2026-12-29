"""
Phase 3 Task 5 API Contract & OpenAPI Verification Suite (tests/test_api_contracts.py)
"""

import sys
import uuid
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
API_DIR = REPO_ROOT / "CAREERWAVEE" / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

import routers.auth as auth_router
from app import app


@pytest.fixture(autouse=True)
def _reset():
    auth_router._rl_store.clear()
    app.config["TESTING"] = True
    yield
    auth_router._rl_store.clear()


def test_healthz_and_survey_contracts():
    c = app.test_client()
    h = c.get("/healthz")
    assert h.status_code == 200
    body = h.get_json()
    assert body["status"] == "ok"
    assert "features" in body

    for cat in ("STEM", "CREATIVE", "FINANCE", "MEDICAL"):
        s = c.get(f"/survey/{cat}")
        assert s.status_code == 200
        assert len(s.get_json()["questions"]) >= 10


def test_recommend_and_cwi_contracts():
    c = app.test_client()
    suffix = uuid.uuid4().hex[:8]
    assert c.post(
        "/api/auth/signup",
        json={"name": "Contract User", "email": f"contract_{suffix}@example.com", "password": "StrongPassword123!"},
    ).status_code == 201
    csrf = c.get_cookie("csrf_token").value

    r = c.post(
        "/recommend",
        json={"category": "MEDICAL", "answers": [5] * 10},
        headers={"X-CSRF-Token": csrf},
    )
    assert r.status_code == 200
    rdata = r.get_json()
    assert rdata["category"] == "MEDICAL"
    assert "recommendations" in rdata
    assert rdata["experimental_ml"]["enabled"] is False

    cwi = c.post(
        "/api/cwi",
        json={
            "category": "FINANCE",
            "career": "Financial Analyst",
            "interest": 82,
            "skill": 78,
            "academics": 85,
            "personality": 80,
            "demand": 76,
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert cwi.status_code == 200
    cdata = cwi.get_json()
    assert 0 <= cdata["cwi"] <= 100
    assert cdata["scoring_method"] == "deterministic"


def test_openapi_spec_valid_and_covers_core_paths():
    spec_path = REPO_ROOT / "docs" / "openapi.yaml"
    assert spec_path.exists()
    text = spec_path.read_text(encoding="utf-8")
    for required_path in (
        "/api/auth/signup:",
        "/api/auth/login:",
        "/api/auth/forgot-password:",
        "/api/auth/reset-password:",
        "/recommend:",
        "/api/cwi:",
        "/api/scout:",
        "/download/pdf:",
    ):
        assert required_path in text
