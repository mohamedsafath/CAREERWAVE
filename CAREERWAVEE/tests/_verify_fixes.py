import ast, pathlib, sys, re

checks = []

# 1. .gitignore exists and covers key patterns
gi = pathlib.Path('.gitignore').read_text()
checks.append(('.gitignore exists',          True))
checks.append(('.gitignore covers .env',     '.env' in gi))
checks.append(('.gitignore covers *.db',     '*.db' in gi or 'careerwave.db' in gi))
checks.append(('.gitignore covers *.pkl',    '*.pkl' in gi))
checks.append(('.gitignore covers .venv',    '.venv' in gi))

# 2. Syntax-check all patched files
for f in [
    'CW/api/app.py', 'CW/api/pdf_report.py', 'CW/api/database.py',
    'CW/api/routers/fit_score.py', 'CW/api/routers/auth.py', 'CW/api/routers/counselor.py',
]:
    try:
        ast.parse(pathlib.Path(f).read_text())
        checks.append((f'SYNTAX OK: {f}', True))
    except SyntaxError as e:
        checks.append((f'SYNTAX ERR: {f} ({e})', False))

# 3. app.py — threaded=True
app_src = pathlib.Path('CW/api/app.py').read_text()
checks.append(('app.py threaded=True', 'threaded=True' in app_src))

# 4. pdf_report.py — no bare except:
pdf_src = pathlib.Path('CW/api/pdf_report.py').read_text()
bare = [l for l in pdf_src.splitlines() if l.strip() == 'except:']
checks.append(('pdf_report.py no bare except', len(bare) == 0))

# 5. fit_score.py — no traceback.format_exc, no bare except:
fs_src = pathlib.Path('CW/api/routers/fit_score.py').read_text()
checks.append(('fit_score.py no traceback.format_exc', 'traceback.format_exc' not in fs_src))
bare_fs = [l for l in fs_src.splitlines() if l.strip() == 'except:']
checks.append(('fit_score.py no bare except',           len(bare_fs) == 0))

# 6. database.py — changeme123 not in any print/log call
db_src = pathlib.Path('CW/api/database.py').read_text()
log_leaks = re.findall(r'(?:print|logging)\s*\([^)]*changeme123', db_src)
checks.append(('database.py changeme123 not in print/log', len(log_leaks) == 0))

# 7. counselor.py — per-user dict instead of shared file
co_src = pathlib.Path('CW/api/routers/counselor.py').read_text()
checks.append(('counselor.py no shared LAST_TOP_CAREER_PATH', 'LAST_TOP_CAREER_PATH' not in co_src))
checks.append(('counselor.py has per-user _user_top_careers',  '_user_top_careers' in co_src))
checks.append(('counselor.py uses threading.Lock',             'threading.Lock()' in co_src))

# 8. auth.py — rate limiting
auth_src = pathlib.Path('CW/api/routers/auth.py').read_text()
checks.append(('auth.py has _check_rate_limit helper', '_check_rate_limit' in auth_src))
checks.append(('auth.py login guarded',                '_check_rate_limit("login")' in auth_src))
checks.append(('auth.py signup guarded',               '_check_rate_limit("signup")' in auth_src))
checks.append(('auth.py returns 429',                  '429' in auth_src))

# Report
passed = sum(1 for _, v in checks if v)
for name, ok in checks:
    print(f'  {"PASS" if ok else "FAIL"}  {name}')

print(f'\nResult: {passed}/{len(checks)} checks passed')
failed = [n for n, v in checks if not v]
if failed:
    print('FAILURES:', failed)
    sys.exit(1)
