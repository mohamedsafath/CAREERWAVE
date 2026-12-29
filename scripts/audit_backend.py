#!/usr/bin/env python3
"""Read-only runtime audit of CareerWave Flask routes, configuration, and SQLite schema.

Uses an isolated temporary database path so workspace/production databases are never
touched, makes no external network calls, and redacts all secret values.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
API_DIR = REPO_ROOT / "CAREERWAVEE" / "CW" / "api"


def inspect_sqlite_schema(db_path: Path) -> dict[str, Any]:
    if not db_path.is_file():
        return {"exists": False, "tables": {}}
    conn = sqlite3.connect(str(db_path))
    try:
        cur = conn.cursor()
        fk_pragma = cur.execute("PRAGMA foreign_keys").fetchone()[0]
        tables_raw = cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        tables: dict[str, Any] = {}
        for (tbl,) in tables_raw:
            cols = [
                {
                    "cid": r[0],
                    "name": r[1],
                    "type": r[2],
                    "notnull": bool(r[3]),
                    "default": r[4],
                    "pk": bool(r[5]),
                }
                for r in cur.execute(f"PRAGMA table_info({tbl})").fetchall()
            ]
            fks = [
                {
                    "id": r[0],
                    "table": r[2],
                    "from": r[3],
                    "to": r[4],
                    "on_delete": r[6],
                }
                for r in cur.execute(f"PRAGMA foreign_key_list({tbl})").fetchall()
            ]
            idxs = [
                {"name": r[1], "unique": bool(r[2])}
                for r in cur.execute(f"PRAGMA index_list({tbl})").fetchall()
            ]
            tables[tbl] = {"columns": cols, "foreign_keys": fks, "indexes": idxs}
        return {
            "exists": True,
            "pragma_foreign_keys": bool(fk_pragma),
            "table_count": len(tables),
            "tables": tables,
        }
    finally:
        conn.close()


def audit_backend(api_dir: Path = API_DIR) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_db = Path(tmpdir) / "backend_audit.db"
        os.environ["CAREERWAVE_DB_PATH"] = str(temp_db)
        os.environ.setdefault("GROQ_API_KEY", "")
        os.environ.setdefault("OPENAI_API_KEY", "")

        if str(api_dir) not in sys.path:
            sys.path.insert(0, str(api_dir))

        import app as cw_app  # noqa: E402
        import database as cw_db  # noqa: E402

        schema_db = temp_db if temp_db.is_file() else Path(cw_db.DB_PATH)

        flask_app = cw_app.app
        routes: list[dict[str, Any]] = []
        for rule in sorted(flask_app.url_map.iter_rules(), key=lambda r: r.rule):
            methods = sorted(m for m in rule.methods if m not in ("HEAD", "OPTIONS"))
            view_fn = flask_app.view_functions.get(rule.endpoint)
            module = getattr(view_fn, "__module__", "")
            qualname = getattr(view_fn, "__qualname__", str(rule.endpoint))
            blueprint = rule.endpoint.split(".", 1)[0] if "." in rule.endpoint else None
            routes.append({
                "rule": rule.rule,
                "methods": methods,
                "endpoint": rule.endpoint,
                "blueprint": blueprint,
                "handler": f"{module}.{qualname}" if module else qualname,
            })

        config_flags = {
            "testing": bool(flask_app.config.get("TESTING", False)),
            "secret_key_configured": bool(flask_app.config.get("SECRET_KEY")),
            "session_cookie_httponly": bool(flask_app.config.get("SESSION_COOKIE_HTTPONLY", False)),
            "session_cookie_secure": bool(flask_app.config.get("SESSION_COOKIE_SECURE", False)),
            "session_cookie_samesite": flask_app.config.get("SESSION_COOKIE_SAMESITE"),
            "groq_api_key_present": bool(os.environ.get("GROQ_API_KEY", "").strip()),
            "openai_api_key_present": bool(os.environ.get("OPENAI_API_KEY", "").strip()),
            "experimental_ml_enabled": bool(cw_app.experimental_ml_enabled()),
            "cwi_model_loaded": cw_app.cwi_model is not None,
            "survey_model_loaded": bool(cw_app.survey_model_available()),
        }

        schema = inspect_sqlite_schema(schema_db)
        return {
            "status": "ok",
            "total_routes": len(routes),
            "blueprints": sorted(flask_app.blueprints.keys()),
            "config_flags": config_flags,
            "routes": routes,
            "sqlite_schema": schema,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-dir", type=Path, default=API_DIR)
    args = parser.parse_args()
    print(json.dumps(audit_backend(args.api_dir), indent=2))


if __name__ == "__main__":
    main()
