"""
Phase 4 Task 6 Browser E2E: Student journeys, 4-category surveys, CWI, PDF downloads,
Scout/Counselor/Resume/Mindmap/Dashboard/Admin, and browser security isolation.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from e2e.conftest import login_via_ui


def test_complete_student_journey_and_pdf_download(live_server, pw_browser):
    base_url = live_server["base_url"]
    ctx = pw_browser.new_context(viewport={"width": 1280, "height": 800}, accept_downloads=True)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    # 1. Signup via UI
    email = f"e2e_stu_{uuid.uuid4().hex[:8]}@example.com"
    page.goto(f"{base_url}/signup.html", wait_until="domcontentloaded")
    page.fill("#signupName", "E2E Journey Student")
    page.fill("#signupEmail", email)
    page.fill("#signupPw", "StrongPass123!")
    with page.expect_navigation(url="**/profile.html", timeout=15000):
        page.click("button[type='submit']")

    # 2. Verify no raw authToken in localStorage and session_token cookie is HttpOnly
    assert page.evaluate("() => localStorage.getItem('authToken')") is None
    assert "session_token=" not in page.evaluate("() => document.cookie")
    cookies = {c["name"]: c for c in ctx.cookies()}
    assert cookies["session_token"]["httpOnly"] is True

    # 3. Update profile and verify persistence across reload
    page.fill("input[name='skills']", "Python, Mathematics, SQL")
    page.click("#profileForm button[type='submit']")
    page.wait_for_selector("#profileMsg.msg-ok", timeout=10000)
    page.reload(wait_until="domcontentloaded")
    page.wait_for_function("() => document.querySelector(\"input[name='skills']\").value.includes('Python')")

    # 4. Survey & recommendation across all 4 categories via UI
    page.goto(f"{base_url}/recommend.html", wait_until="domcontentloaded")
    for btn_cat, expected_cat in (("STEM", "STEM"), ("MEDICAL", "MEDICAL"), ("ARTS", "CREATIVE"), ("FINANCE", "FINANCE")):
        page.click(f"button[onclick=\"loadSurvey('{btn_cat}')\"]")
        page.wait_for_selector("#surveyBox input[type='radio']", timeout=10000)
        q_count = page.locator("#surveyBox .scale-group").count()
        assert q_count >= 10
        for idx in range(1, q_count + 1):
            page.check(f"input[name='q{idx}'][value='5']")
        page.click("#surveyBox button[onclick^='submitSurvey']")
        page.wait_for_selector("#resultBox .results-summary", timeout=15000)
        summary_text = page.locator("#resultBox .results-summary").inner_text()
        assert expected_cat in summary_text or btn_cat in summary_text
        assert "exploratory career guidance" in summary_text.lower()

    # 5. Download PDF via real browser download event (async enqueue -> poll -> download)
    with page.expect_download(timeout=20000) as dl_info:
        page.evaluate("""() => {
            downloadPdfAsync({
                category: 'FINANCE',
                top_career: 'Financial Analyst',
                careers: ['Financial Analyst', 'Chartered Accountant'],
                strength: 'Quantitative Analysis',
                score: 4.8,
                skills: ['Financial Modeling', 'Excel'],
                exams: ['CFA'],
                universities: ['SRCC'],
                internships: ['Goldman Sachs']
            });
        }""")
    download = dl_info.value
    dl_path = download.path()
    assert dl_path is not None
    pdf_bytes = Path(dl_path).read_bytes()
    assert pdf_bytes.startswith(b"%PDF-")
    assert b"%%EOF" in pdf_bytes[-64:]

    # 6. CWI calculation via UI
    page.goto(f"{base_url}/cwi.html", wait_until="domcontentloaded")
    page.wait_for_selector("select[name='career']", timeout=10000)
    page.select_option("select[name='career']", index=0)
    page.select_option("select[name='category']", "STEM")
    page.fill("input[name='interest']", "85")
    page.fill("input[name='skill']", "82")
    page.fill("input[name='academics']", "88")
    page.fill("input[name='personality']", "80")
    page.fill("input[name='demand']", "90")
    page.click("#cwiForm button[type='submit']")
    page.wait_for_selector("#cwiResult .fit-label", timeout=10000)
    assert "/100" in page.locator("#cwiResult").inner_text()

    # 7. Scout chat offline fallback & XSS safety
    page.goto(f"{base_url}/scout.html", wait_until="domcontentloaded")
    page.wait_for_selector("#scoutEmptyState", timeout=5000)
    xss_probe = "<img src=x onerror=window.__xssTriggered=true> Suggest STEM skills"
    page.fill("#userInput", xss_probe)
    page.click("#sendBtn")
    page.wait_for_selector(".chat-bubble.ai", timeout=15000)
    assert page.evaluate("() => Boolean(window.__xssTriggered)") is False

    # 8. Dashboard redirect preserves query & hash and shows synthetic provenance
    page.goto(f"{base_url}/dashboard.html?tab=trends#summary", wait_until="domcontentloaded")
    page.wait_for_url("**/data_dashboard.html?tab=trends#summary", timeout=10000)
    page.wait_for_selector("#statsContainer:not(.hidden-container)", timeout=15000)
    assert "SYNTHETIC" in page.locator("#dashProvenance").inner_text()

    # 9. Disabled password recovery UI returns 503 message cleanly
    page.goto(f"{base_url}/forgot_password.html", wait_until="domcontentloaded")
    page.fill("#emailInput", email)
    page.click("#sendCodeBtn")
    page.wait_for_selector("#step1Msg.msg-err", timeout=10000)
    assert "unavailable" in page.locator("#step1Msg").inner_text().lower()

    # 10. Logout and verify protected page redirects back to login
    page.goto(f"{base_url}/profile.html", wait_until="domcontentloaded")
    with page.expect_navigation(url="**/login.html", timeout=15000):
        page.click("#logoutBtn")
    page.goto(f"{base_url}/profile.html", wait_until="domcontentloaded")
    page.wait_for_url("**/login.html", timeout=10000)

    assert errors == [], f"Unexpected JS pageerrors: {errors}"
    ctx.close()


def test_admin_isolation_and_interactive_tools(live_server, pw_browser):
    base_url = live_server["base_url"]

    # Regular student cannot access admin UI
    ctx_stu = pw_browser.new_context()
    p_stu = ctx_stu.new_page()
    stu_email = f"nonadm_{uuid.uuid4().hex[:8]}@example.com"
    p_stu.goto(f"{base_url}/signup.html", wait_until="domcontentloaded")
    p_stu.fill("#signupName", "Regular Student")
    p_stu.fill("#signupEmail", stu_email)
    p_stu.fill("#signupPw", "StrongPass123!")
    with p_stu.expect_navigation(url="**/profile.html", timeout=15000):
        p_stu.click("button[type='submit']")
    p_stu.goto(f"{base_url}/admin.html", wait_until="domcontentloaded")
    p_stu.wait_for_selector("#deniedScreen", state="visible", timeout=10000)

    # Resume enhancement offline fallback
    p_stu.goto(f"{base_url}/resume.html", wait_until="domcontentloaded")
    p_stu.fill("#name", "Regular Student")
    p_stu.fill("#email", stu_email)
    p_stu.fill("#phone", "9999999999")
    p_stu.click("#step1 button.resume-btn")
    p_stu.click("#step2 button:has-text('Next')")
    p_stu.fill("#objective", "Seeking a software engineering internship.")
    p_stu.click("#step3 .ai-enhance-btn")
    p_stu.wait_for_function("() => document.getElementById('hint_objective').textContent.includes('Enhanced')", timeout=15000)

    # Career mindmap loads career list
    p_stu.goto(f"{base_url}/career_mindmap.html", wait_until="domcontentloaded")
    p_stu.wait_for_function("() => document.querySelectorAll('#careerSelect option').length > 1", timeout=10000)
    ctx_stu.close()

    # Admin context sees user table
    ctx_adm = pw_browser.new_context()
    p_adm = ctx_adm.new_page()
    login_via_ui(p_adm, base_url, live_server["admin_email"], live_server["admin_pass"])
    p_adm.goto(f"{base_url}/admin.html", wait_until="domcontentloaded")
    p_adm.wait_for_selector("#adminContent", state="visible", timeout=10000)
    p_adm.wait_for_function("() => document.querySelectorAll('#usersBody tr').length >= 1", timeout=10000)
    ctx_adm.close()
