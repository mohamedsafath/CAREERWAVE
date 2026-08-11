"""
CareerWave – Static Code Analysis
Covers: unused imports, print statements, str(e) leaks, inline imports,
        TODO/FIXME, dead router files, CORS config, duplicate logic,
        missing input-size limits.
"""
import ast
import pathlib
import re
import sys
import collections

ROOT = pathlib.Path(__file__).parent
API  = ROOT / "CW" / "api"

issues = collections.defaultdict(list)

SKIP_DIRS = {"__pycache__"}
SKIP_FILES = {"train_", "generate_and_train", "check_model", "make_admin",
              "predict_cwi", "cwi_score", "extract_careers"}


def skip(f):
    for part in f.parts:
        if part in SKIP_DIRS:
            return True
    for bad in SKIP_FILES:
        if bad in f.name:
            return True
    return False


py_files = sorted(f for f in API.rglob("*.py") if not skip(f))

for f in py_files:
    try:
        src = f.read_text(errors="replace")
        tree = ast.parse(src, filename=str(f))
    except SyntaxError as e:
        issues["SYNTAX_ERROR"].append(f"{f.relative_to(ROOT)}: {e}")
        continue

    rel = str(f.relative_to(ROOT))
    lines = src.splitlines()

    # ── 1. Possibly unused imports ──
    imported = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.asname or alias.name.split(".")[0]
                imported[name] = node.lineno
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name != "*":
                    name = alias.asname or alias.name
                    imported[name] = node.lineno

    used_names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    used_attrs  = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    all_used = used_names | used_attrs

    for name, lineno in sorted(imported.items()):
        if name not in all_used and len(name) > 1:
            issues["POSSIBLY_UNUSED_IMPORT"].append(
                f"{rel}:{lineno} — '{name}'"
            )

    # ── 2. print() debug statements left in production code ──
    for ln, line in enumerate(lines, 1):
        s = line.strip()
        if s.startswith("print(") or s.startswith("print ("):
            issues["DEBUG_PRINT"].append(f"{rel}:{ln}: {s[:90]}")

    # ── 3. str(e) / str(err) leaking internal error detail into HTTP responses ──
    for ln, line in enumerate(lines, 1):
        if re.search(r'str\(e(?:rr|xc)?\)', line) and ("jsonify" in line or '"error"' in line or "'error'" in line):
            issues["ERROR_DETAIL_LEAK"].append(f"{rel}:{ln}: {line.strip()[:100]}")

    # ── 4. Inline / mid-function imports ──
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if getattr(node, "col_offset", 0) > 0:
                mod = getattr(node, "module", None) or (node.names[0].name if node.names else "?")
                issues["INLINE_IMPORT"].append(f"{rel}:{node.lineno} — import {mod}")

    # ── 5. TODO / FIXME / HACK ──
    for ln, line in enumerate(lines, 1):
        if re.search(r'\b(TODO|FIXME|HACK|XXX)\b', line, re.I):
            issues["TODO_FIXME"].append(f"{rel}:{ln}: {line.strip()[:80]}")

    # ── 6. Hardcoded secrets / credentials ──
    for ln, line in enumerate(lines, 1):
        if re.search(r'(password|secret|api_key)\s*=\s*["\'][^"\']{4,}["\']', line, re.I):
            issues["HARDCODED_SECRET"].append(f"{rel}:{ln}: {line.strip()[:80]}")

    # ── 7. Mutable default arguments ──
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for default in node.args.defaults + node.args.kw_defaults:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    issues["MUTABLE_DEFAULT_ARG"].append(
                        f"{rel}:{node.lineno} — def {node.name}() uses mutable default"
                    )


# ── 8. Dead router files (not registered in app.py) ──
app_src = (API / "app.py").read_text()
for rf in sorted((API / "routers").glob("*.py")):
    if rf.name == "__init__.py":
        continue
    bp_name = rf.stem + "_bp"
    if bp_name not in app_src:
        issues["UNREGISTERED_ROUTER"].append(
            f"CW/api/routers/{rf.name} — blueprint '{bp_name}' not registered in app.py"
        )

# ── 9. CORS check in app.py ──
if "CORS(app)" in app_src:
    if "origins" not in app_src and "allow_origins" not in app_src:
        issues["CORS_WILDCARD"].append(
            "CW/api/app.py — CORS(app) with no origin restriction (allows * by default)"
        )

# ── 10. Missing Content-Length / request size limit ──
if "MAX_CONTENT_LENGTH" not in app_src:
    issues["NO_REQUEST_SIZE_LIMIT"].append(
        "CW/api/app.py — app.config['MAX_CONTENT_LENGTH'] not set (no upload size cap)"
    )

# ── 11. Duplicate route paths ──
route_pattern = re.compile(r"@app\.route\(['\"](.+?)['\"]")
route_counts = collections.Counter(route_pattern.findall(app_src))
for route, count in route_counts.items():
    if count > 1:
        issues["DUPLICATE_ROUTE"].append(f"app.py — '{route}' defined {count} times")

# ── 12. recommend.py and scout.py use FastAPI (dead code) ──
for dead in ["CW/api/routers/recommend.py", "CW/api/routers/scout.py",
             "CW/api/routers/survey.py", "CW/api/routers/categories.py"]:
    p = ROOT / dead
    first_line = p.read_text().splitlines()[0] if p.exists() else ""
    if "fastapi" in first_line.lower():
        issues["DEAD_FASTAPI_ROUTER"].append(
            f"{dead} — uses FastAPI (project runs Flask); this file is unreachable dead code"
        )

# ── Print results ──
total_issues = sum(len(v) for v in issues.values())
print(f"\n{'='*62}")
print(f"  STATIC ANALYSIS — {total_issues} issues found across {len(py_files)} files")
print(f"{'='*62}")

severity_order = [
    "SYNTAX_ERROR", "HARDCODED_SECRET", "DEAD_FASTAPI_ROUTER",
    "UNREGISTERED_ROUTER", "CORS_WILDCARD", "NO_REQUEST_SIZE_LIMIT",
    "ERROR_DETAIL_LEAK", "DUPLICATE_ROUTE",
    "DEBUG_PRINT", "INLINE_IMPORT", "TODO_FIXME",
    "POSSIBLY_UNUSED_IMPORT", "MUTABLE_DEFAULT_ARG",
]
# Print in severity order, then any remaining
printed = set()
for cat in severity_order + sorted(issues.keys()):
    if cat in printed or cat not in issues:
        continue
    printed.add(cat)
    items = issues[cat]
    print(f"\n  [{cat}] — {len(items)} instance(s)")
    for item in items[:15]:
        print(f"    • {item}")
    if len(items) > 15:
        print(f"    … and {len(items)-15} more")

print()
sys.exit(0)
