# Backend Regression Report (Phase 3, Task 5)

## Local vs Remote Test-Count Reconciliation
In Task 3.4:
- **Local:** `116 passed, 2 skipped` (116 collected, 2 skipped or environment-gated depending on local model/data presence).
- **Remote CI:** `114 passed, 2 skipped` (`114 + 2 = 116` total collected tests!). The 2 skipped tests in GitHub Actions are the optional-artifact tests in `tests/test_release_readiness.py` / `tests/test_phase2_e2e.py` that `pytest.skip(...)` when gitignored `.pkl` or generated CSVs are absent in a clean checkout. All 21 test modules ran on both local Python 3.13.5 and remote Ubuntu Python 3.12.16.

## Task 3.5 Additions
- `tests/test_pdf_modernization.py` (7 tests)
- `tests/test_scout_reliability.py` (4 tests)
- `tests/test_api_contracts.py` (3 tests)
