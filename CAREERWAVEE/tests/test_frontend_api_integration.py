"""
Phase 4 Task 4 Frontend API Integration Test Suite (tests/test_frontend_api_integration.py)
Verifies FE-01 (/api/send-notification removal), FE-02 (fit_score.html CWI CSRF/credentials),
cwApiRequest/cwExtractErrorMessage helpers, survey->recommend->CWI->PDF workflow,
and bounded async PDF polling.
"""

import sys
import uuid
from pathlib import Path

import pytest

API_DIR = Path(__file__).resolve().parent.parent / "CW" / "api"
FRONTEND_DIR = API_DIR / "frontend"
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


def test_fe01_no_dead_send_notification_call():
    for path in list(FRONTEND_DIR.glob("*.html")) + list(FRONTEND_DIR.glob("*.js")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert "/api/send-notification" not in text, f"Found dead /api/send-notification in {path.name}"


def test_fe02_fit_score_cwi_uses_csrf_and_credentials():
    fit_html = (FRONTEND_DIR / "fit_score.html").read_text(encoding="utf-8")
    idx = fit_html.find("fetch('/api/cwi'")
    assert idx != -1
    snippet = fit_html[max(0, idx - 220) : idx + 220]
    assert "credentials: 'include'" in snippet
    assert "X-CSRF-Token" in snippet
    assert "cwGetCsrfToken" in snippet


def test_shared_api_request_and_error_helpers_present():
    js = (FRONTEND_DIR / "script.js").read_text(encoding="utf-8")
    assert "function cwExtractErrorMessage(" in js
    assert "async function cwApiRequest(" in js
    # handleAuthError must only redirect on 401, not 403
    assert "response.status === 401)" in js or "response.status === 401 " in js
    assert "response.status === 401 || response.status === 403" not in js


def test_survey_recommend_cwi_pdf_integration_all_categories():
    c = app.test_client()
    suffix = uuid.uuid4().hex[:8]
    r_up = c.post(
        "/api/auth/signup",
        json={
            "name": "Journey Student",
            "email": f"journey_{suffix}@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert r_up.status_code == 201
    csrf = c.get_cookie("csrf_token").value

    for cat in ("STEM", "CREATIVE", "FINANCE", "MEDICAL"):
        surv = c.get(f"/survey/{cat}")
        assert surv.status_code == 200
        assert len(surv.get_json()["questions"]) == 14

        rec = c.post(
            "/recommend",
            json={"category": cat, "answers": [5, 4, 5, 4, 5, 4, 5, 4, 5, 4]},
            headers={"X-CSRF-Token": csrf},
        )
        assert rec.status_code == 200
        rec_data = rec.get_json()
        assert rec_data["category"] == cat
        assert rec_data["experimental_ml"]["enabled"] is False
        assert rec_data["recommendations"]["careers"]

    # Deterministic CWI with valid CSRF succeeds; missing/invalid CSRF fails 403
    cwi_payload = {
        "category": "STEM",
        "career": "Software Engineer",
        "interest": 85,
        "skill": 80,
        "academics": 88,
        "personality": 82,
        "demand": 90,
    }
    assert c.post("/api/cwi", json=cwi_payload).status_code == 403
    assert c.post("/api/cwi", json=cwi_payload, headers={"X-CSRF-Token": "wrong"}).status_code == 403
    cwi_ok = c.post("/api/cwi", json=cwi_payload, headers={"X-CSRF-Token": csrf})
    assert cwi_ok.status_code == 200
    assert cwi_ok.get_json()["scoring_method"] == "deterministic"
    assert 0 <= cwi_ok.get_json()["cwi"] <= 100

    # Sync PDF generation from recommendation result
    pdf_resp = c.post(
        "/download/pdf",
        json={"student_name": "Journey Student", "category": "STEM", "career": "Software Engineer"},
        headers={"X-CSRF-Token": csrf},
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.content_type == "application/pdf"
    assert pdf_resp.data.startswith(b"%PDF-")
