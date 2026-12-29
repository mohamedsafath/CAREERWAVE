"""
Phase 4 Task 5 Frontend CDN Resilience Tests (tests/test_frontend_cdn_resilience.py)
Verifies local profile-avatar.svg replaces Flaticon CDN, external JS CDNs are deferred,
and Chart.js / jsPDF fallbacks exist for offline/CDN-blocked environments.
"""

from pathlib import Path

FRONTEND_DIR = Path(__file__).resolve().parents[1] / "CW" / "api" / "frontend"


def test_local_avatar_svg_replaces_flaticon_cdn():
    assert (FRONTEND_DIR / "profile-avatar.svg").exists()
    for p in FRONTEND_DIR.glob("*.html"):
        text = p.read_text(encoding="utf-8", errors="ignore")
        assert "cdn-icons-png.flaticon.com" not in text, f"Flaticon CDN still in {p.name}"


def test_external_js_cdns_are_deferred_with_fallbacks():
    dash = (FRONTEND_DIR / "data_dashboard.html").read_text(encoding="utf-8")
    assert '<script defer src="https://cdn.jsdelivr.net/npm/chart.js"></script>' in dash
    assert "typeof Chart !== 'undefined'" in dash
    assert "dashboardTableFallback" in dash

    fit = (FRONTEND_DIR / "fit_score.html").read_text(encoding="utf-8")
    assert '<script defer src="https://cdnjs.cloudflare.com/ajax/libs/html2pdf.js/0.10.1/html2pdf.bundle.min.js"></script>' in fit

    resume = (FRONTEND_DIR / "resume.html").read_text(encoding="utf-8")
    assert '<script defer src="https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js"></script>' in resume
    assert "typeof window.jspdf === 'undefined'" in resume
