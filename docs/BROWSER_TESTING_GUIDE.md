# CareerWave Browser Testing Guide

## 1. Dependencies (Development-Only)

Browser automation dependencies are pinned in `requirements-dev.txt` (kept strictly separate from production `requirements.txt`):
- `playwright==1.66.1`
- `pytest-playwright==0.10.0`
- `axe-playwright-python==0.1.10`

## 2. Local Setup

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m playwright install chromium
```

On Ubuntu / CI runners:

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m playwright install chromium --with-deps
```

## 3. Running the Playwright E2E Suite

```bash
cd CAREERWAVEE
PYTHONPATH=tests ../.venv/bin/pytest -q tests/e2e/
```

The session fixture (`CAREERWAVEE/tests/e2e/conftest.py`) automatically:
- Starts an ephemeral Werkzeug `make_server` Flask server on `127.0.0.1:<free_port>`.
- Creates a temporary SQLite DB in pytest's `tmp_path_factory`.
- Clears `GROQ_API_KEY` and `OPENAI_API_KEY`, disables experimental ML (`CAREERWAVE_ENABLE_EXPERIMENTAL_ML=0`), disables password recovery, and sets `CAREERWAVE_SESSION_COOKIE_SECURE=0` for localhost HTTP.
- Seeds one synthetic admin user and tears down the server & DB after tests complete.

## 4. CI Integration

`.github/workflows/ci.yml` defines a dedicated `browser-e2e` job alongside the existing `test` job so both offline Python tests and real Chromium E2E tests execute on every push and pull request.
