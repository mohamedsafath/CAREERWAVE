"""
Phase 4 Task 3 Responsive Layout Contracts Regression Suite (tests/test_responsive_contracts.py)
Verifies viewport meta tags, box-sizing, responsive containers, table/chart wrappers,
and mobile auth card CSS rules.
"""

from pathlib import Path

FRONTEND_DIR = Path(__file__).resolve().parents[1] / "CW" / "api" / "frontend"


def test_all_pages_have_viewport_meta():
    for html_path in sorted(FRONTEND_DIR.glob("*.html")):
        text = html_path.read_text(encoding="utf-8", errors="ignore")
        assert 'name="viewport"' in text, f"{html_path.name} missing viewport meta"


def test_responsive_css_foundations_and_auth_cards():
    theme_css = (FRONTEND_DIR / "theme-common.css").read_text(encoding="utf-8")
    for token in (
        "box-sizing: border-box",
        "overflow-x: hidden",
        ".cw-table-wrap",
        ".cw-chart-wrap",
        ".cw-mindmap-wrap",
        "@media (max-width: 768px)",
    ):
        assert token in theme_css, f"Missing responsive rule {token} in theme-common.css"

    styles_css = (FRONTEND_DIR / "styles.css").read_text(encoding="utf-8")
    assert "flex-wrap: wrap" in styles_css
    assert "overflow-x: hidden;" in styles_css

    for auth_page in ("login.html", "signup.html", "forgot_password.html"):
        text = (FRONTEND_DIR / auth_page).read_text(encoding="utf-8")
        assert "@media (max-width: 480px)" in text, f"{auth_page} missing mobile breakpoint"
        assert "margin: 0;" in text, f"{auth_page} missing button margin reset"

    admin_html = (FRONTEND_DIR / "admin.html").read_text(encoding="utf-8")
    assert "cw-table-wrap" in admin_html
