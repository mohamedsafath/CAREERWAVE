"""
Phase 4 Task 6 Browser E2E: All 18 HTML pages & genuine viewport verification.
"""

from __future__ import annotations

from pathlib import Path
import uuid

import pytest
from e2e.conftest import login_via_ui

SCREENSHOT_DIR = Path("/tmp/cw_e2e_screenshots")


def test_all_18_pages_render_authenticated_and_public(live_server, pw_browser):
    base_url = live_server["base_url"]
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Public pages
    ctx_pub = pw_browser.new_context(viewport={"width": 1440, "height": 900})
    page_pub = ctx_pub.new_page()
    pub_errors = []
    page_pub.on("pageerror", lambda err: pub_errors.append(str(err)))

    for p in ("splash.html", "login.html", "signup.html", "forgot_password.html", "logout.html"):
        resp = page_pub.goto(f"{base_url}/{p}", wait_until="domcontentloaded")
        assert resp is not None and resp.status == 200, f"{p} returned {resp}"
        assert page_pub.title().strip() != ""
    assert pub_errors == [], f"Public page errors: {pub_errors}"
    ctx_pub.close()

    # 2. Authenticated student pages (register via real UI)
    ctx_stu = pw_browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx_stu.new_page()
    stu_errors = []
    page.on("pageerror", lambda err: stu_errors.append(str(err)))

    stu_email = f"pages_{uuid.uuid4().hex[:8]}@example.com"
    page.goto(f"{base_url}/signup.html", wait_until="domcontentloaded")
    page.fill("#signupName", "Page Audit Student")
    page.fill("#signupEmail", stu_email)
    page.fill("#signupPw", "StrongPass123!")
    with page.expect_navigation(url="**/profile.html", timeout=15000):
        page.click("button[type='submit']")

    student_pages = [
        "index.html",
        "profile.html",
        "user_survey.html",
        "recommend.html",
        "cwi.html",
        "fit_score.html",
        "scout.html",
        "counselor.html",
        "resume.html",
        "career_mindmap.html",
        "data_dashboard.html",
        "dashboard.html",
    ]
    for p in student_pages:
        resp = page.goto(f"{base_url}/{p}", wait_until="domcontentloaded")
        assert resp is not None and resp.status == 200, f"{p} returned {resp}"
        if p == "dashboard.html":
            page.wait_for_url("**/data_dashboard.html", timeout=10000)
        assert not page.url.endswith("login.html"), f"{p} unexpectedly redirected to login"
        if p in ("index.html", "recommend.html", "cwi.html", "data_dashboard.html"):
            page.screenshot(path=str(SCREENSHOT_DIR / f"{p[:-5]}_1440x900.png"))
    assert stu_errors == [], f"Student page errors: {stu_errors}"
    ctx_stu.close()

    # 3. Authenticated admin page
    ctx_adm = pw_browser.new_context(viewport={"width": 1440, "height": 900})
    page_adm = ctx_adm.new_page()
    adm_errors = []
    page_adm.on("pageerror", lambda err: adm_errors.append(str(err)))
    login_via_ui(page_adm, base_url, live_server["admin_email"], live_server["admin_pass"])
    page_adm.goto(f"{base_url}/admin.html", wait_until="domcontentloaded")
    page_adm.wait_for_selector("#adminContent", state="visible", timeout=10000)
    page_adm.screenshot(path=str(SCREENSHOT_DIR / "admin_1440x900.png"))
    assert adm_errors == [], f"Admin page errors: {adm_errors}"
    ctx_adm.close()


@pytest.mark.parametrize(
    "width,height",
    [
        (1920, 1080),
        (1440, 900),
        (1280, 800),
        (768, 1024),
        (390, 844),
        (360, 800),
        (320, 568),
    ],
)
def test_genuine_viewport_widths_and_no_mobile_login_clipping(live_server, pw_browser, width, height):
    base_url = live_server["base_url"]
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    ctx = pw_browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()

    for p in ("login.html", "signup.html", "forgot_password.html"):
        page.goto(f"{base_url}/{p}", wait_until="domcontentloaded")
        metrics = page.evaluate(
            """() => ({
                innerWidth: window.innerWidth,
                innerHeight: window.innerHeight,
                scrollWidth: document.documentElement.scrollWidth
            })"""
        )
        assert metrics["innerWidth"] == width
        assert metrics["innerHeight"] == height
        assert metrics["scrollWidth"] <= width + 1, f"{p} overflowed at {width}x{height}: {metrics}"

    if width in (390, 320):
        page.goto(f"{base_url}/login.html", wait_until="domcontentloaded")
        btn_box = page.locator("button[type='submit']").bounding_box()
        eye_box = page.locator(".eye-btn").bounding_box()
        assert btn_box is not None and btn_box["x"] >= 0 and (btn_box["x"] + btn_box["width"]) <= width + 1
        assert eye_box is not None and eye_box["x"] >= 0 and (eye_box["x"] + eye_box["width"]) <= width + 1
        page.screenshot(path=str(SCREENSHOT_DIR / f"login_{width}x{height}.png"))

    ctx.close()
