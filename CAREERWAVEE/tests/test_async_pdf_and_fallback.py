"""
Async PDF & LLM Fallback Test Suite (tests/test_async_pdf_and_fallback.py)
Verifies PDF generation/downloads and LLM primary-to-fallback provider failover.
"""

import sys
from pathlib import Path
from unittest.mock import patch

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
    """Verify PDF report generation endpoint returns valid application/pdf binary stream."""
    payload = {
        "career": "Data Scientist",
        "student_name": "Test Student",
        "recommendations": {
            "career_skills": {"Data Scientist": ["Python", "SQL", "Machine Learning"]},
            "career_exams": {"Data Scientist": ["GATE", "GRE"]},
            "career_colleges": {"Data Scientist": ["IIT Bombay", "IISc Bangalore"]}
        }
    }
    resp = client.post("/download/pdf", json=payload)
    assert resp.status_code == 200
    assert resp.content_type == "application/pdf"
    assert len(resp.data) > 500  # Non-empty PDF payload


def test_llm_fallback_resilience():
    """Verify call_llm triggers fallback provider when primary provider raises an exception."""
    # Mock primary provider failure (Groq exception) and verify fallback execution
    with patch("services.llm_client._call_groq", side_effect=Exception("Primary Groq API unreachable/rate-limited")):
        with patch("services.llm_client._call_fallback", return_value="Fallback LLM response content") as mock_fallback:
            reply = call_llm("Explain machine learning", system_prompt="You are a helpful assistant")
            assert mock_fallback.called
            assert reply == "Fallback LLM response content"
