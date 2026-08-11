import os
import sys
import uuid
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
API_DIR = ROOT / "CW" / "api"

if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

os.environ.setdefault("GROQ_API_KEY", "")

from app import app  # noqa: E402
from database import get_db  # noqa: E402


@pytest.fixture(scope="session")
def flask_app():
    app.config.update(TESTING=True)
    return app


@pytest.fixture()
def client(flask_app):
    with flask_app.test_client() as c:
        yield c


@pytest.fixture(scope="session")
def auth_headers(flask_app):
    email = f"qa_session_{uuid.uuid4().hex[:10]}@example.com"
    password = "QaStrong!123"

    token = None
    with flask_app.test_client() as c:
        for _ in range(3):
            signup = c.post(
                "/api/auth/signup",
                json={"email": email, "password": password, "full_name": "QA User"},
            )
            if signup.status_code in (200, 201):
                token = (signup.get_json() or {}).get("token")
                break

        if not token:
            login = c.post("/api/auth/login", json={"email": email, "password": password})
            if login.status_code in (200,):
                token = (login.get_json() or {}).get("token")

    assert token
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def db_conn():
    conn = get_db()
    try:
        yield conn
    finally:
        conn.close()
