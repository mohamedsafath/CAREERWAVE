"""
Shared Playwright E2E fixtures for CareerWave.
Starts an isolated local Flask server on an ephemeral port with a temporary SQLite DB,
empty external AI keys, experimental ML disabled, and password recovery disabled.
"""

from __future__ import annotations

import os
import socket
import sys
import threading
import time
import urllib.request
import uuid
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

API_DIR = Path(__file__).resolve().parents[2] / "CW" / "api"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="session")
def live_server(tmp_path_factory):
    db_dir = tmp_path_factory.mktemp("cw_e2e_db")
    db_path = db_dir / "careerwave_e2e.db"

    os.environ["CAREERWAVE_DB_PATH"] = str(db_path)
    os.environ["GROQ_API_KEY"] = ""
    os.environ["OPENAI_API_KEY"] = ""
    os.environ["CAREERWAVE_EXPERIMENTAL_ML"] = "false"
    os.environ["CAREERWAVE_PASSWORD_RESET_ENABLED"] = "false"
    os.environ["CAREERWAVE_SECURE_COOKIES"] = "false"
    os.environ["CAREERWAVE_ENV"] = "development"

    if str(API_DIR) not in sys.path:
        sys.path.insert(0, str(API_DIR))

    import database as db
    from app import app

    db.init_db()
    admin_email = f"e2e_admin_{uuid.uuid4().hex[:6]}@example.com"
    admin_pass = "AdminStrong123!"
    db.create_user(admin_email, admin_pass)
    db.promote_to_admin(admin_email)

    port = _free_port()
    server = make_server("127.0.0.1", port, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    for _ in range(40):
        try:
            with urllib.request.urlopen(f"{base_url}/healthz", timeout=1) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(0.15)

    yield {
        "base_url": base_url,
        "db_path": db_path,
        "admin_email": admin_email,
        "admin_pass": admin_pass,
    }

    server.shutdown()
    thread.join(timeout=5)


@pytest.fixture(scope="session")
def pw_browser():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        yield browser
        browser.close()


def login_via_ui(page, base_url: str, email: str, password: str) -> None:
    page.goto(f"{base_url}/login.html", wait_until="domcontentloaded")
    page.fill("#loginEmail", email)
    page.fill("#loginPw", password)
    with page.expect_navigation(url="**/index.html", timeout=15000):
        page.click("button[type='submit']")
