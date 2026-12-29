"""Tests for scripts/audit_frontend.py."""

from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.audit_frontend import audit_frontend


def test_audit_frontend_discovers_all_pages_and_no_legacy_tokens():
    report = audit_frontend()
    assert report["status"] == "ok"
    assert report["html_count"] == 18
    assert report["js_count"] == 2
    assert report["css_count"] == 3
    names = {p["file"] for p in report["pages"]}
    assert {"index.html", "login.html", "signup.html", "recommend.html", "cwi.html", "admin.html"}.issubset(names)
