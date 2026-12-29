"""
Phase 4 Task 6 Browser E2E: CDN-blocked resilience & axe-core accessibility + keyboard tests.
"""

from __future__ import annotations

import uuid

from axe_playwright_python.sync_playwright import Axe
from e2e.conftest import login_via_ui


def test_cdn_blocked_resilience_on_dashboard_and_resume(live_server, pw_browser):
    base_url = live_server["base_url"]
    ctx = pw_browser.new_context(viewport={"width": 1280, "height": 800})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def _block_external_cdns(route):
        url = route.request.url
        if url.startswith("http://127.0.0.1") or url.startswith("http://localhost"):
            route.continue_()
        else:
            route.abort()

    page.route("**/*", _block_external_cdns)

    # Register student
    email = f"cdn_{uuid.uuid4().hex[:8]}@example.com"
    page.goto(f"{base_url}/signup.html", wait_until="domcontentloaded")
    page.fill("#signupName", "CDN Test Student")
    page.fill("#signupEmail", email)
    page.fill("#signupPw", "StrongPass123!")
    with page.expect_navigation(url="**/profile.html", timeout=15000):
        page.click("button[type='submit']")

    # Data dashboard still renders stats and #dashboardTableFallback without Chart.js CDN
    page.goto(f"{base_url}/data_dashboard.html", wait_until="domcontentloaded")
    page.wait_for_selector("#dashboardTableFallback table", timeout=15000)
    assert page.locator("#dashboardTableFallback tbody tr").count() > 0

    # Local profile avatar loads cleanly
    avatar_ok = page.evaluate(
        "() => { const img = document.getElementById('profile_icon'); return Boolean(img && img.complete && img.naturalWidth > 0); }"
    )
    assert avatar_ok is True

    # Resume page renders without uncaught errors when jsPDF CDN is blocked
    page.goto(f"{base_url}/resume.html", wait_until="domcontentloaded")
    assert errors == [], f"Uncaught JS errors under CDN block: {errors}"
    ctx.close()


def test_axe_accessibility_and_keyboard_navigation(live_server, pw_browser):
    base_url = live_server["base_url"]
    ctx = pw_browser.new_context(viewport={"width": 1280, "height": 800})
    page = ctx.new_page()
    axe = Axe()

    # Check login.html
    page.goto(f"{base_url}/login.html", wait_until="domcontentloaded")
    res_login = axe.run(page)
    critical_login = [v for v in res_login.response["violations"] if v.get("impact") == "critical"]
    assert critical_login == [], f"Critical axe violations on login.html: {critical_login}"

    # Keyboard Tab navigation on login form
    page.keyboard.press("Tab")
    assert page.evaluate("() => document.activeElement.id") == "loginEmail"

    # Log in as admin and check index.html & cwi.html
    login_via_ui(page, base_url, live_server["admin_email"], live_server["admin_pass"])

    for p in ("index.html", "cwi.html", "data_dashboard.html"):
        page.goto(f"{base_url}/{p}", wait_until="domcontentloaded")
        res = axe.run(page)
        critical = [v for v in res.response["violations"] if v.get("impact") == "critical"]
        assert critical == [], f"Critical axe violations on {p}: {critical}"

    # Keyboard Escape dismisses #profile_dropdown and returns focus to #profile_icon
    page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
    if page.locator("#obSkip").count() > 0:
        page.click("#obSkip")
    page.click("#profile_icon")
    page.wait_for_selector("#profile_dropdown", state="visible", timeout=5000)
    page.keyboard.press("Escape")
    page.wait_for_selector("#profile_dropdown", state="hidden", timeout=5000)
    assert page.evaluate("() => document.activeElement.id") == "profile_icon"

    ctx.close()
