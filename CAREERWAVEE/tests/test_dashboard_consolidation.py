"""
Phase 4 Task 5 Dashboard Consolidation Tests (tests/test_dashboard_consolidation.py)
Verifies FE-06 resolution: canonical data_dashboard.html, legacy dashboard.html redirect,
SYNTHETIC_DEMO_AGGREGATE provenance labeling, and accessible tabular fallback.
"""

import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent / "CW" / "api"
FRONTEND_DIR = API_DIR / "frontend"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app import app


def test_legacy_dashboard_redirects_to_canonical_and_preserves_route():
    client = app.test_client()
    r_legacy = client.get("/dashboard.html")
    assert r_legacy.status_code == 200
    body = r_legacy.get_data(as_text=True)
    assert "data_dashboard.html" in body
    assert "window.location.replace" in body

    r_canon = client.get("/data_dashboard.html")
    assert r_canon.status_code == 200
    canon_body = r_canon.get_data(as_text=True)
    assert "SYNTHETIC_DEMO_AGGREGATE" in canon_body
    assert "dashboardTableFallback" in canon_body


def test_master_dashboard_api_returns_synthetic_provenance():
    client = app.test_client()
    r = client.get("/api/master-dashboard")
    assert r.status_code == 200
    data = r.get_json()
    assert data["provenance"] in ("SYNTHETIC_DEMO_AGGREGATE", "SYNTHETIC_RULE_APPROXIMATION")
    assert isinstance(data["career_labels"], list) and len(data["career_labels"]) > 0
