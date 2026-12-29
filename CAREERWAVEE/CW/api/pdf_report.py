"""
Modernized fpdf2 PDF report generator for CareerWave.
- Uses modern fpdf2 >= 2.7 APIs (XPos/YPos, text=, bytes(pdf.output())) with zero deprecation warnings.
- Loads DejaVuSans Unicode TTF from matplotlib when available, with safe fallback to core helvetica.
- Wraps long text cleanly with multi_cell and prevents Unicode encoding crashes.
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

from flask import send_file
from fpdf import FPDF
from fpdf.enums import XPos, YPos


def _find_dejavu_fonts() -> tuple[Path | None, Path | None]:
    try:
        import matplotlib

        ttf_dir = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
        reg = ttf_dir / "DejaVuSans.ttf"
        bold = ttf_dir / "DejaVuSans-Bold.ttf"
        if reg.exists():
            return reg, bold if bold.exists() else reg
    except Exception:
        pass
    return None, None


def _load_supported_codepoints(ttf_path: Path | None) -> set[int] | None:
    if ttf_path is None:
        return None
    try:
        from fontTools.ttLib import TTFont

        font = TTFont(str(ttf_path), lazy=True)
        cmap = font.getBestCmap() or {}
        font.close()
        return set(cmap.keys())
    except Exception:
        return None


def _safe_text(value: Any, supported_cps: set[int] | None, *, unicode_font: bool) -> str:
    text = "" if value is None else str(value)
    if not unicode_font:
        return text.encode("latin-1", errors="replace").decode("latin-1")
    if supported_cps is None:
        return text
    cleaned = []
    for ch in text:
        cp = ord(ch)
        if cp < 32 and ch not in ("\n", "\r", "\t"):
            continue
        if ch in ("\n", "\r", "\t") or cp in supported_cps:
            cleaned.append(ch)
        else:
            cleaned.append("?")
    return "".join(cleaned)


def _as_list(value: Any) -> list[str]:
    if not isinstance(value, (list, tuple)):
        return []
    return [str(item) for item in value if item is not None and str(item).strip()]


def generate_pdf_report_bytes(data: dict) -> bytes:
    """Render a CareerWave career analysis report as PDF bytes."""
    if not isinstance(data, dict):
        data = {}

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    reg_ttf, bold_ttf = _find_dejavu_fonts()
    unicode_font = False
    supported_cps: set[int] | None = None
    font_family = "helvetica"

    if reg_ttf is not None:
        try:
            pdf.add_font("DejaVuSans", style="", fname=str(reg_ttf))
            pdf.add_font("DejaVuSans", style="B", fname=str(bold_ttf or reg_ttf))
            font_family = "DejaVuSans"
            unicode_font = True
            supported_cps = _load_supported_codepoints(reg_ttf)
        except Exception:
            font_family = "helvetica"
            unicode_font = False
            supported_cps = None

    def s(val: Any) -> str:
        return _safe_text(val, supported_cps, unicode_font=unicode_font)

    def write_heading(title: str) -> None:
        pdf.ln(3)
        pdf.set_font(font_family, style="B", size=12)
        pdf.cell(0, 8, text=s(title), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font(font_family, style="", size=10)

    def write_line(text: str) -> None:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(0, 6, text=s(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Title
    pdf.set_font(font_family, style="B", size=16)
    pdf.cell(0, 10, text=s("CareerWave Career Analysis Report"), align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(4)

    # Core summary fields
    pdf.set_font(font_family, style="", size=11)
    student_name = str(data.get("student_name") or "").strip()
    if student_name:
        write_line(f"Student: {student_name}")
    career = str(data.get("career") or "").strip()
    if career:
        write_line(f"Primary Career: {career}")
    write_line(f"Category: {data.get('category', '')}")
    write_line(f"Score: {data.get('score', '')}")
    write_line(f"Strength: {data.get('strength', '')}")
    if data.get("cwi") is not None and str(data.get("cwi")).strip() != "":
        write_line(f"CareerWave Index (CWI): {data.get('cwi')}/100")

    reasons = _as_list(data.get("reasons"))
    if reasons:
        write_heading("Supporting Reasons")
        for r in reasons:
            write_line(f"- {r}")

    sections = [
        ("Top Careers", _as_list(data.get("careers"))),
        ("Skills", _as_list(data.get("skills"))),
        ("Exams", _as_list(data.get("exams"))),
        ("Universities", _as_list(data.get("universities"))),
        ("Internships", _as_list(data.get("internships"))),
    ]
    for title, items in sections:
        write_heading(title)
        if items:
            for item in items:
                write_line(f"- {item}")
        else:
            write_line("- None specified")

    disclaimer = str(
        data.get("disclaimer")
        or "Note: CareerWave recommendations and CWI scores are exploratory educational guidance, not definitive career assignments."
    )
    pdf.ln(4)
    pdf.set_font(font_family, style="", size=9)
    write_line(disclaimer)

    return bytes(pdf.output())


def generate_pdf_report(data: dict):
    """Return a Flask send_file attachment response for the generated PDF report."""
    pdf_bytes = generate_pdf_report_bytes(data)
    buf = io.BytesIO(pdf_bytes)
    return send_file(
        buf,
        as_attachment=True,
        download_name="career_analysis.pdf",
        mimetype="application/pdf",
    )
