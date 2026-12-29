"""
Async PDF & LLM Fallback Test Suite (tests/test_async_pdf_and_fallback.py)
Verifies PDF generation/downloads and LLM primary-to-fallback provider failover.
"""

import sys
from pathlib import Path
from unittest.mock import patch, Mock

API_DIR = Path(__file__).resolve().parent.parent / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

import pytest
from app import app
from services.llm_client import call_llm


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def test_pdf_download_generation(client):
    """Verify PDF report generation endpoint returns valid application/pdf binary stream for authenticated users."""
    import uuid
    suffix = uuid.uuid4().hex[:8]
    signup_resp = client.post(
        "/api/auth/signup",
        json={
            "name": "PDF Test Student",
            "username": f"pdfuser_{suffix}",
            "email": f"pdfuser_{suffix}@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert signup_resp.status_code == 201
    csrf_cookie = client.get_cookie("csrf_token")
    csrf_token = csrf_cookie.value if csrf_cookie else ""

    payload = {
        "career": "Data Scientist",
        "student_name": "Test Student",
        "recommendations": {
            "career_skills": {"Data Scientist": ["Python", "SQL", "Machine Learning"]},
            "career_exams": {"Data Scientist": ["GATE", "GRE"]},
            "career_colleges": {"Data Scientist": ["IIT Bombay", "IISc Bangalore"]}
        }
    }
    resp = client.post(
        "/download/pdf",
        json=payload,
        headers={"X-CSRF-Token": csrf_token},
    )
    assert resp.status_code == 200
    assert resp.content_type == "application/pdf"
    assert len(resp.data) > 500  # Non-empty PDF payload


def test_llm_fallback_resilience(monkeypatch):
    """Exercise the actual provider interfaces without contacting either service."""
    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    reply = Mock(status_code=200)
    reply.json.return_value = {"choices": [{"message": {"content": "Fallback LLM response content"}}]}
    with patch("groq.Groq", side_effect=RuntimeError("simulated outage")):
        with patch("requests.post", return_value=reply) as fallback:
            result = call_llm("Explain machine learning", system_prompt="You are a helpful assistant")
            assert result == "Fallback LLM response content"
            fallback.assert_called_once()

def test_llm_offline_fallback(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    with patch("groq.Groq") as primary, patch("requests.post") as secondary:
        result = call_llm("Explain machine learning")
        assert isinstance(result, str) and result
        primary.assert_not_called()
        secondary.assert_not_called()
