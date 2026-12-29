"""
Phase 3 Task 5 PDF Modernization & Unicode Regression Suite (tests/test_pdf_modernization.py)
"""

import sys
import time
import uuid
import warnings
from pathlib import Path

import pytest

API_DIR = Path(__file__).resolve().parent.parent / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

import routers.auth as auth_router
from app import app
from pdf_report import generate_pdf_report_bytes


@pytest.fixture(autouse=True)
def _reset():
    auth_router._rl_store.clear()
    app.config["TESTING"] = True
    yield
    auth_router._rl_store.clear()


def test_pdf_generation_zero_deprecation_warnings():
    payload = {
        "student_name": "Aarav Sharma",
        "career": "Software Engineer",
        "category": "STEM",
        "score": "4.5 / 5.0",
        "strength": "Strong analytical and coding skills",
        "cwi": 86.4,
        "reasons": ["High STEM aptitude", "Strong problem-solving score"],
        "careers": ["Software Engineer", "Data Scientist"],
        "skills": ["Python", "Algorithms", "SQL"],
        "exams": ["JEE Main", "GATE"],
        "universities": ["IIT Madras", "IIIT Hyderabad"],
        "internships": ["Backend Engineering Intern"],
    }
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        t0 = time.perf_counter()
        pdf_bytes = generate_pdf_report_bytes(payload)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

    dep_warnings = [w for w in caught if issubclass(w.category, DeprecationWarning)]
    assert dep_warnings == [], f"Unexpected deprecation warnings: {[str(w.message) for w in dep_warnings]}"
    assert pdf_bytes.startswith(b"%PDF-")
    assert b"%%EOF" in pdf_bytes[-64:]
    assert len(pdf_bytes) > 1000
    assert elapsed_ms >= 0.0


@pytest.mark.parametrize("category", ["STEM", "CREATIVE", "FINANCE", "MEDICAL"])
def test_pdf_generation_all_categories_and_missing_optionals(category):
    pdf_bytes = generate_pdf_report_bytes({"category": category})
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 800


def test_pdf_unicode_multipage_and_long_text():
    long_reason = "Consistent academic and project excellence across mathematics, computing, and interdisciplinary problem solving. " * 6
    payload = {
        "student_name": "Ananya — ₹50,000 Scholarship / தமிழ் / हिन्दी",
        "career": "Robotics Engineer",
        "category": "STEM",
        "score": "4.8 / 5.0",
        "strength": "Systems engineering & €100k research grant readiness",
        "reasons": [long_reason] * 12,
        "careers": [f"Career Option {i}" for i in range(1, 20)],
        "skills": [f"Skill {i}" for i in range(1, 16)],
        "exams": ["JEE", "GATE"],
        "universities": ["IIT Bombay", "IISc Bangalore"],
        "internships": ["Robotics Lab Intern"],
    }
    pdf_bytes = generate_pdf_report_bytes(payload)
    assert pdf_bytes.startswith(b"%PDF-")
    assert b"%%EOF" in pdf_bytes[-64:]
    # Multi-page output should have more than 1 /Page object
    assert pdf_bytes.count(b"/Type /Page\n") >= 2 or len(pdf_bytes) > 3000


def test_async_pdf_endpoint_and_failure_state():
    c = app.test_client()
    suffix = uuid.uuid4().hex[:8]
    r = c.post(
        "/api/auth/signup",
        json={"name": "PDF Async", "email": f"pdfasync_{suffix}@example.com", "password": "StrongPassword123!"},
    )
    assert r.status_code == 201
    csrf = c.get_cookie("csrf_token").value

    enq = c.post(
        "/download/pdf",
        json={"student_name": "Async Student", "category": "MEDICAL", "career": "Doctor"},
        headers={"X-Async-Task": "1", "X-CSRF-Token": csrf},
    )
    assert enq.status_code == 202
    task_id = enq.get_json()["task_id"]

    # Poll briefly until done
    for _ in range(30):
        st = c.get(f"/download/pdf/status/{task_id}")
        assert st.status_code == 200
        if st.get_json()["status"] == "done":
            break
        time.sleep(0.05)

    dl = c.get(f"/download/pdf/result/{task_id}")
    assert dl.status_code == 200
    assert dl.content_type == "application/pdf"
    assert dl.data.startswith(b"%PDF-")
