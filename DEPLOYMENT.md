# Deploy CareerWave

## Current status
The Flask application can start without model artifacts or AI keys, but this is a
limited-mode deployment, not a production-ready release. Do not expose it to real
student data until the release checklist in docs/PRODUCTION_READINESS.md is met.

## Local setup (Python 3.12)
From the repository root:

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    cp .env.example .env
    cd CAREERWAVEE/CW/api
    python app.py

Open http://localhost:5050. To start the production WSGI entry point from the
repository root:

    python -m gunicorn --chdir CAREERWAVEE/CW/api --workers 1 --threads 4 --bind 127.0.0.1:5050 app:app

The single worker is intentional: task results and rate limits currently live
in process memory. Do not scale workers until shared state is implemented.

## Render
Use the root render.yaml configuration. The working directory for dependency
installation is the repository root. Gunicorn changes into the API directory
so existing top-level imports resolve. The /healthz endpoint is a liveness
check with feature indicators, not an assertion of full ML availability.

Set GROQ_API_KEY using the hosting dashboard only, if you want to enable the
provider. Never commit credentials or student data. Password recovery is
intentionally unavailable until verified email delivery is implemented.
CAREERWAVE_SECURE_COOKIES=true is set for HTTPS.

SQLite defaults to CAREERWAVEE/CW/api/careerwave.db. For a persistent storage
environment set CAREERWAVE_DB_PATH to an absolute path on durable storage.
An ephemeral hosting filesystem may lose data on restart or redeployment;
do not use it to store real student accounts. A persistent database migration
and backup/restore test are release gates, not configured by this change.

## Offline CI

    python -m pip install pytest==9.2.0
    export GROQ_API_KEY='' OPENAI_API_KEY=''
    export CAREERWAVE_DB_PATH="$(mktemp -d)/careerwave-test.db"
    cd CAREERWAVEE
    python -m pytest -q tests/test_fit_score.py tests/test_unified_decision_engine.py tests/test_auth.py tests/test_release_readiness.py tests/test_auth_edge_cases.py tests/test_async_pdf_and_fallback.py tests/test_privacy.py tests/test_cascading_delete.py

Live-provider and historical audit scripts are intentionally excluded from
this offline suite; run a separate validated integration suite before release.
