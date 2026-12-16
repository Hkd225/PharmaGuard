# 8. Formal Test Results

## Historical baseline (sebelum PDF/DOCX)
```
Python regression before PDF/DOCX changes:
410 passed / 0 failed / 0 skipped / 3 warnings / 668.48 s / exit code 0
Environment: PYTHONPATH=src, PHARMAGUARD_LLM_BASE_URL=http://127.0.0.1:1
Database: temporary test database; production not connected.
```

## Gate B (setelah export)
```
Export regression: 6 passed (tests/regression/test_report_export.py)
PDF : generated, opened and parsed with PyMuPDF; sections and evidence text verified.
DOCX: ZIP/WordprocessingML valid; document.xml parsed; editable tables verified with python-docx.
Authorization: cross-investigation -> 403.
Missing resources: unknown investigation -> 404; no report -> 404.
Citation integrity: hypothesis evidence IDs resolve and belong to the investigation.
```
Artifacts: `pharmaguard_export_artifacts/export_sample.pdf` (SHA-256 `8e70e9c5...201db919`) dan `export_sample.docx` (SHA-256 `ab24ffeb...40eb9f`). Detail: `docs/final_completion/reports/export_validation_report.md`.

## Final post-export full regression

Final post-export full regression (actual):
```
Command : .venv\Scripts\python.exe -m pytest tests -q
Env     : PYTHONPATH=src, PHARMAGUARD_LLM_BASE_URL=http://127.0.0.1:1
Result  : 416 passed / 0 failed / 0 skipped / 3 warnings
Duration: 1049.02 s (0:17:29)
Exit    : 0
DB      : temporary test database; production not connected
```
416 = 410 historical baseline + 6 Gate B export tests.

## Historical frontend / API evidence (dari laporan sebelumnya)
- React Vitest 5 passed; TypeScript 0 error; ESLint 0 error / 15 warning; build PASS.
- Playwright 11 passed + 4 pilot login passed.
- API E2E 27 investigations / 243 stages HTTP 200.
- Backup/restore PASS pada isolated DB.

## Not performed
- Browser download E2E: NOT PERFORMED.
- Human usability: NOT PERFORMED.
- Independent validation: NOT PERFORMED.
