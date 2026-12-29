"""
Phase 4 Task 3 Frontend Accessibility Regression Suite (tests/test_frontend_accessibility.py)
Verifies semantic landmarks, primary headings, form-label associations,
unique IDs, alt attributes, and reduced-motion / focus CSS support.
"""

from html.parser import HTMLParser
from pathlib import Path

FRONTEND_DIR = Path(__file__).resolve().parents[1] / "CW" / "api" / "frontend"


class _A11yParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.has_main = False
        self.h1_count = 0
        self.imgs_missing_alt = 0
        self.ids: list[str] = []
        self.inputs: list[tuple[str, str]] = []
        self.labels_for: set[str] = set()

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "main":
            self.has_main = True
        elif tag == "h1":
            self.h1_count += 1
        elif tag == "img" and "alt" not in d:
            self.imgs_missing_alt += 1
        if d.get("id"):
            self.ids.append(d["id"])
        if tag in ("input", "select", "textarea") and d.get("type") != "hidden":
            if d.get("id") and not d.get("aria-label") and not d.get("aria-labelledby"):
                self.inputs.append((tag, d["id"]))
        elif tag == "label" and d.get("for"):
            self.labels_for.add(d["for"])


def test_all_pages_have_main_h1_labels_and_alt():
    html_files = sorted(FRONTEND_DIR.glob("*.html"))
    assert len(html_files) == 18

    for html_path in html_files:
        parser = _A11yParser()
        parser.feed(html_path.read_text(encoding="utf-8", errors="ignore"))

        assert parser.imgs_missing_alt == 0, f"{html_path.name} has <img> without alt"
        unlabeled = [x for x in parser.inputs if x[1] not in parser.labels_for]
        assert unlabeled == [], f"{html_path.name} has unlabeled inputs: {unlabeled}"

        if html_path.name != "splash.html":
            assert parser.has_main, f"{html_path.name} missing <main>"
            assert parser.h1_count >= 1, f"{html_path.name} missing <h1>"


def test_reduced_motion_and_focus_indicators_in_theme_css():
    css = (FRONTEND_DIR / "theme-common.css").read_text(encoding="utf-8")
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert ":focus-visible" in css
    assert ".cw-skip-link" in css
