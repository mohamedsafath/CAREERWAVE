"""Tests for scripts/audit_backend.py using isolated temporary databases."""

from pathlib import Path
import sqlite3
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.audit_backend import audit_backend, inspect_sqlite_schema


def test_inspect_sqlite_schema_missing_and_valid(tmp_path):
    assert inspect_sqlite_schema(tmp_path / "missing.db")["exists"] is False

    db_path = tmp_path / "sample.db"
    conn = sqlite3.connect(str(db_path))
    conn.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
    conn.commit()
    conn.close()

    res = inspect_sqlite_schema(db_path)
    assert res["exists"] is True
    assert res["table_count"] == 1
    assert "items" in res["tables"]


def test_audit_backend_enumerates_routes_without_exposing_secrets():
    report = audit_backend()
    assert report["status"] == "ok"
    assert report["total_routes"] >= 50
    assert set(["auth", "counselor", "fit_score"]).issubset(set(report["blueprints"]))
    assert report["sqlite_schema"]["table_count"] == 10
    # Ensure no secret string values appear in config_flags
    for k, v in report["config_flags"].items():
        if k == "session_cookie_samesite":
            assert v in (None, "Lax", "Strict", "None")
        else:
            assert isinstance(v, (bool, type(None)))
