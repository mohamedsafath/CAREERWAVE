"""
Phase 3 Task 5 Scout AI & LLM Reliability Test Suite (tests/test_scout_reliability.py)
"""

import sys
import time
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

API_DIR = Path(__file__).resolve().parent.parent / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

import routers.auth as auth_router
from app import app
from services.llm_client import call_llm, stream_llm


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    auth_router._rl_store.clear()
    app.config["TESTING"] = True
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    yield
    auth_router._rl_store.clear()


def test_call_llm_offline_fallback_without_keys():
    t0 = time.perf_counter()
    reply = call_llm("How do I prepare for Data Science?")
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert isinstance(reply, str) and len(reply) > 20
    assert elapsed_ms >= 0.0


def test_call_llm_groq_timeout_and_empty_response_fallback(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake-groq-key")

    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = TimeoutError("Groq timed out")
    with patch("groq.Groq", return_value=mock_client):
        reply = call_llm("Explain ML careers")
        assert "recommend focusing" in reply.lower()

    # Empty/None Groq response falls back safely
    empty_resp = MagicMock()
    empty_resp.choices = [MagicMock(message=MagicMock(content="   "))]
    mock_client.chat.completions.create.side_effect = None
    mock_client.chat.completions.create.return_value = empty_resp
    with patch("groq.Groq", return_value=mock_client):
        reply2 = call_llm("Explain ML careers")
        assert "recommend focusing" in reply2.lower()


def test_stream_llm_offline_sse_chunks():
    chunks = list(stream_llm("Hello Scout"))
    assert len(chunks) > 1
    assert all(c.startswith("data: ") and c.endswith("\n\n") for c in chunks)


def test_scout_endpoint_handles_malformed_and_offline_requests():
    c = app.test_client()
    suffix = uuid.uuid4().hex[:8]
    assert c.post(
        "/api/auth/signup",
        json={"name": "Scout User", "email": f"scout_{suffix}@example.com", "password": "StrongPassword123!"},
    ).status_code == 201
    csrf = c.get_cookie("csrf_token").value

    ok = c.post("/api/scout", json={"message": "Suggest STEM skills"}, headers={"X-CSRF-Token": csrf})
    assert ok.status_code == 200
    assert ok.get_json().get("reply")

    bad = c.post("/api/scout", data="not-json", content_type="text/plain", headers={"X-CSRF-Token": csrf})
    assert bad.status_code == 415
    assert bad.get_json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"
