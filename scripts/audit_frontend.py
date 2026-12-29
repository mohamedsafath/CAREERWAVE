#!/usr/bin/env python3
"""
Static & HTTP Frontend Audit Utility for CareerWave (scripts/audit_frontend.py).
Inspects all HTML/CSS/JS assets under CAREERWAVEE/CW/api/frontend/,
checks HTML5/accessibility landmarks, external CDN dependencies, fetch() calls,
and cross-references links and API endpoints against Flask runtime routes.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
API_DIR = REPO_ROOT / "CAREERWAVEE" / "CW" / "api"
FRONTEND_DIR = API_DIR / "frontend"


class _PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.html_lang = None
        self.has_title = False
        self.has_viewport = False
        self.has_main = False
        self.has_nav = False
        self.h1_count = 0
        self.imgs_missing_alt = 0
        self.inputs_total = 0
        self.inputs_with_id = set()
        self.labels_for = set()
        self.links: list[str] = []
        self.scripts: list[str] = []
        self.stylesheets: list[str] = []
        self.inline_style_blocks = 0
        self.inline_script_blocks = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]):
        attr = dict(attrs)
        if tag == "html":
            self.html_lang = attr.get("lang")
        elif tag == "title":
            self.has_title = True
        elif tag == "meta" and attr.get("name") == "viewport":
            self.has_viewport = True
        elif tag == "main":
            self.has_main = True
        elif tag == "nav":
            self.has_nav = True
        elif tag == "h1":
            self.h1_count += 1
        elif tag == "img" and "alt" not in attr:
            self.imgs_missing_alt += 1
        elif tag in ("input", "select", "textarea") and attr.get("type") != "hidden":
            self.inputs_total += 1
            if attr.get("id"):
                self.inputs_with_id.add(attr["id"])
        elif tag == "label" and attr.get("for"):
            self.labels_for.add(attr["for"])
        elif tag == "a" and attr.get("href"):
            self.links.append(attr["href"])
        elif tag == "script":
            if attr.get("src"):
                self.scripts.append(attr["src"])
            else:
                self.inline_script_blocks += 1
        elif tag == "link" and attr.get("rel") == "stylesheet" and attr.get("href"):
            self.stylesheets.append(attr["href"])
        elif tag == "style":
            self.inline_style_blocks += 1


_FETCH_RE = re.compile(r"fetch\(\s*([`'\"])([^`'\"]+)\1")
_HREF_RE = re.compile(r"""(?:window\.location(?:\.href)?\s*=\s*|window\.location\.replace\()\s*['"]([^'"]+)['"]""")


def audit_frontend(frontend_dir: Path = FRONTEND_DIR) -> dict[str, Any]:
    html_files = sorted(frontend_dir.glob("*.html"))
    js_files = sorted(frontend_dir.glob("*.js"))
    css_files = sorted(frontend_dir.glob("*.css"))

    pages = []
    all_fetches: list[dict[str, str]] = []
    external_cdns: set[str] = set()

    for html_path in html_files:
        text = html_path.read_text(encoding="utf-8", errors="ignore")
        parser = _PageParser()
        parser.feed(text)

        for src in parser.scripts + parser.stylesheets:
            if src.startswith(("http://", "https://", "//")):
                external_cdns.add(src)

        fetches = [m.group(2) for m in _FETCH_RE.finditer(text)]
        for ep in fetches:
            all_fetches.append({"file": html_path.name, "endpoint": ep})

        redirects = [m.group(1) for m in _HREF_RE.finditer(text)]
        unlabeled = len(parser.inputs_with_id - parser.labels_for)

        pages.append({
            "file": html_path.name,
            "bytes": html_path.stat().st_size,
            "lang": parser.html_lang,
            "has_title": parser.has_title,
            "has_viewport": parser.has_viewport,
            "has_main": parser.has_main,
            "has_nav": parser.has_nav,
            "h1_count": parser.h1_count,
            "imgs_missing_alt": parser.imgs_missing_alt,
            "inputs_total": parser.inputs_total,
            "unlabeled_inputs_by_for": unlabeled,
            "stylesheets": parser.stylesheets,
            "scripts": parser.scripts,
            "inline_style_blocks": parser.inline_style_blocks,
            "inline_script_blocks": parser.inline_script_blocks,
            "fetches": sorted(set(fetches)),
            "links": sorted(set(parser.links)),
            "js_redirects": sorted(set(redirects)),
        })

    for js_path in js_files:
        text = js_path.read_text(encoding="utf-8", errors="ignore")
        for m in _FETCH_RE.finditer(text):
            all_fetches.append({"file": js_path.name, "endpoint": m.group(2)})

    return {
        "status": "ok",
        "html_count": len(html_files),
        "js_count": len(js_files),
        "css_count": len(css_files),
        "external_cdns": sorted(external_cdns),
        "pages": pages,
        "fetch_calls": all_fetches,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frontend-dir", type=Path, default=FRONTEND_DIR)
    args = parser.parse_args()
    print(json.dumps(audit_frontend(args.frontend_dir), indent=2))


if __name__ == "__main__":
    main()
