import io
from fpdf import FPDF
from flask import send_file

def generate_pdf_report_bytes(data: dict) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    try:
        pdf.set_font("Arial", size=14)
    except Exception:
        pdf.set_font("helvetica", size=14)
    pdf.cell(0, 10, txt="Career Analysis Report", ln=True, align='C')
    pdf.ln(10)
    try:
        pdf.set_font("Arial", size=12)
    except Exception:
        pdf.set_font("helvetica", size=12)
    pdf.cell(0, 10, f"Category: {data.get('category', '')}", ln=True)
    pdf.cell(0, 10, f"Score: {data.get('score', '')}", ln=True)
    pdf.cell(0, 10, f"Strength: {data.get('strength', '')}", ln=True)
    pdf.ln(5)
    pdf.cell(0, 10, "Top Careers:", ln=True)
    for c in data.get('careers', []):
        pdf.cell(0, 10, f"- {c}", ln=True)
    pdf.ln(5)
    pdf.cell(0, 10, "Skills:", ln=True)
    for s in data.get('skills', []):
        pdf.cell(0, 10, f"- {s}", ln=True)
    pdf.ln(5)
    pdf.cell(0, 10, "Exams:", ln=True)
    for e in data.get('exams', []):
        pdf.cell(0, 10, f"- {e}", ln=True)
    pdf.ln(5)
    pdf.cell(0, 10, "Universities:", ln=True)
    for u in data.get('universities', []):
        pdf.cell(0, 10, f"- {u}", ln=True)
    pdf.ln(5)
    pdf.cell(0, 10, "Internships:", ln=True)
    for i in data.get('internships', []):
        pdf.cell(0, 10, f"- {i}", ln=True)
    raw = pdf.output(dest='S')
    return bytes(raw) if isinstance(raw, (bytes, bytearray)) else raw.encode('latin1')

def generate_pdf_report(data):
    pdf_bytes = generate_pdf_report_bytes(data)
    buf = io.BytesIO(pdf_bytes)
    return send_file(buf, as_attachment=True, download_name="career_analysis.pdf", mimetype='application/pdf')
