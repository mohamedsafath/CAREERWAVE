# PDF Unicode & Language Support

## Supported Scripts & Symbols
- When `matplotlib` is installed (part of `requirements.txt`), `pdf_report.py` loads `DejaVuSans.ttf` and `DejaVuSans-Bold.ttf` and inspects supported codepoints via `fontTools.ttLib.TTFont`.
- **Verified Supported:** ASCII, accented Latin characters, punctuation (`—`, `–`), and currency symbols (`₹`, `€`, `£`, `¥`).
- **Unsupported / Deferred Scripts:** Complex Indic scripts (Tamil, Hindi/Devanagari) and emojis are not in `DejaVuSans` and require HarfBuzz/Raqm text shaping plus dedicated Noto Sans Indic fonts.
- **Safe Fallback:** Characters outside the active font's glyph map are replaced with `?` via `_safe_text()` so `FPDFUnicodeEncodingException` never crashes report generation. Full Tamil/Hindi PDF shaping is deferred as future enhancement.
