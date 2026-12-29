"""
Phase 4 Task 2 Design System & Shared UI Component Regression Tests (tests/test_design_system.py)
"""

import re
from pathlib import Path

FRONTEND_DIR = Path(__file__).resolve().parents[1] / "CW" / "api" / "frontend"


def test_no_duplicate_theme_common_css_imports():
    html_files = sorted(FRONTEND_DIR.glob("*.html"))
    assert len(html_files) == 18
    for html_path in html_files:
        text = html_path.read_text(encoding="utf-8", errors="ignore")
        matches = re.findall(r'<link[^>]+href=["\']theme-common\.css[^"\']*["\']', text)
        if html_path.name == "splash.html":
            assert len(matches) <= 1
        else:
            assert len(matches) == 1, f"{html_path.name} has {len(matches)} theme-common.css imports"
            assert "theme-common.css?v=20261229ds1" in matches[0]


def test_design_tokens_and_shared_components_defined():
    css = (FRONTEND_DIR / "theme-common.css").read_text(encoding="utf-8")
    for token in (
        "--cw-bg:",
        "--cw-surface:",
        "--cw-border:",
        "--cw-accent:",
        "--cw-accent-secondary:",
        "--cw-text:",
        "--cw-muted:",
        "--cw-danger:",
        "--cw-success:",
        "--cw-warning:",
        "--cw-radius:",
        "--cw-space-4:",
    ):
        assert token in css, f"Missing design token {token}"

    for cls in (
        ".cw-btn",
        ".cw-btn-primary",
        ".cw-btn-secondary",
        ".cw-btn-outline",
        ".cw-btn-danger",
        ".cw-input",
        ".cw-label",
        ".cw-field",
        ".cw-select",
        ".cw-form-error",
        ".cw-container",
        ".cw-card",
        ".cw-grid",
        ".cw-alert",
        ".cw-alert-success",
        ".cw-alert-error",
        ".cw-empty",
        ".cw-spinner",
        ".cw-nav-active",
    ):
        assert cls in css, f"Missing shared component class {cls}"


def test_shared_js_helpers_and_no_legacy_tokens():
    js = (FRONTEND_DIR / "script.js").read_text(encoding="utf-8")
    for symbol in ("Escape", "initActiveNav", "cwShowAlert", "cwSetLoading", "cwEscapeHtml"):
        assert symbol in js, f"Missing shared JS helper/handler {symbol}"
    assert "authToken" not in js
    assert "Bearer " not in js
