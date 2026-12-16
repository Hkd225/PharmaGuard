# Release Checklist

Release target: **DEMO-READY - SYNTHETIC PoC**
Tanggal: 2026-12-07

Status: PASS · VERIFIED · MITIGATED · NOT IMPLEMENTED · BLOCKED (external) · NOT PERFORMED · ACCEPTED LIMITATION

## A. Run experience
| Item | Status | Bukti |
|---|---|---|
| One-command startup | PASS | `scripts/run_pharmaguard_demo.ps1` (React di `/app`, tanpa Streamlit) |
| API healthy | PASS | `/health` 200 |
| React UI served by FastAPI | PASS | `http://127.0.0.1:8000/app` · Streamlit = legacy, tidak dinyalakan |
| DB path verified | PASS | `PRAGMA database_list` (temp/demo path) |
| Production DB not used | PASS | banner + isolation checks |
| Startup logs | PASS | `%LOCALAPPDATA%\Temp\opencode\pharmaguard_demo_logs` |
| Safe shutdown | PASS | `scripts/stop_pharmaguard_demo.ps1` |
| Safe reset | PASS | `scripts/reset_pharmaguard_demo.ps1 -Confirm` |

## B. User experience
| Item | Status | Catatan |
|---|---|---|
| Mode Demo vs Pilot | PASS | `-Mode demo|pilot`, database terpisah, tidak ada fallback diam-diam |
| Navigasi 16 halaman | PASS | termasuk Demo Center dan Help Center |
| Onboarding pengguna baru | PASS | dapat dilewati/diulang |
| Help Center | PASS | istilah & alur kerja |
| Detail teknis tersembunyi default | PASS | JSON/validator di expander "Detail teknis" |
| Create investigation | PASS | AppTest |
| Upload document | PASS | manual (file uploader tidak dapat disimulasikan) |
| 9-stage pipeline dari UI | PASS | AppTest workflow |
| Evidence / timeline / RCA / CAPA / SOP / report | PASS | render dari API |
| Human review & approval | PASS | AppTest |
| Audit trail | PASS | role-based |
| Demo Center | PASS | 3 AppTest |
| Tidak ada tombol AI approval | PASS | tidak ada |
| Human usability | NOT PERFORMED | protokol tersedia |

## C. End-to-end demonstration
| Item | Status |
|---|---|
| Synthetic scenario preset | PASS (DEMO-01..04) |
| Full 9-stage workflow | PASS |
| Artifacts reopenable | PASS |
| Evidence provenance resolves | PASS |
| CAPA remains proposed | PASS |
| Report remains draft | PASS |
| AI approval denied (403) | PASS |
| Authorized human approval | PASS |
| Audit visible | PASS |
| Demo repeatable after reset | PASS (script; reset tidak otomatis) |

## D. Reliability
| Item | Status |
|---|---|
| No known blocking failure in demo workflow | PASS (scope yang diuji) |
| Full regression | PASS - latest full run recorded in `docs/final_validation_report.md` (React + pilot closure) |
| Error/retry paths | MITIGATED |
| No unauthorized mutation | PASS |
| No data corruption | PASS (temp DB checks) |
| No production DB writes | PASS |

## E. Documentation
| Item | Status |
|---|---|
| Quickstart | PASS `docs/QUICKSTART.md` |
| User guide | PASS `docs/USER_GUIDE.md` |
| Demo walkthrough | PASS `docs/DEMO_WALKTHROUGH.md` |
| Troubleshooting | PASS `docs/TROUBLESHOOTING.md` |
| Release checklist | PASS (dokumen ini) |
| Residual risk register | PASS `docs/residual_risk_register.md` |

## F. Honest release status

Digunakan: **`DEMO-READY - SYNTHETIC PoC`**

Tidak digunakan: PRODUCTION READY · GMP COMPLIANT · REGULATORILY VALIDATED · INDEPENDENTLY VALIDATED.

## Blocker / belum selesai
- OIDC external IdP: NOT IMPLEMENTED (integration-ready).
- External signed audit checkpoint: NOT IMPLEMENTED.
- Human usability evaluation: NOT PERFORMED.
- Independent validation: NOT PERFORMED.
- Full P95/P99 at high concurrency, semantic scale, LLM grounding recall: NOT MEASURED.
- Privileged DB admin rewrite: ACCEPTED LIMITATION.

---

## React / Pilot closure (2026-12-08)

| Item | Status |
|---|---|
| React primary UI served at `/app` | PASS |
| Streamlit not started by launcher | PASS |
| Browser E2E (Playwright) | PASS - 11 passed, 4 pilot specs skipped in demo run |
| Pilot browser login (real server) | PASS - 4 passed (valid, invalid, reload, logout) |
| Pilot persistence across 2 API restarts | PASS - investigation, documents, EV IDs, timeline, hypotheses, CAPA, report reopened |
| ESLint | PASS - 0 errors, 15 react-refresh warnings (dev HMR only) |
| Typecheck / build / Vitest | PASS |
| Accessibility (axe) | PASS - 0 critical/serious on 5 main pages |
| Responsive viewports | PASS - 1366x768, 1440x900, 1024x768, 768x1024, 390x844 (no overflow) |
| Human usability evaluation | NOT PERFORMED |
| Independent validation | NOT PERFORMED |
| OIDC / external checkpoint | NOT IMPLEMENTED |

Status remains **DEMO-READY / CONTROLLED LOCAL PILOT** for the verified scope; not GMP-compliant and not production-ready.
