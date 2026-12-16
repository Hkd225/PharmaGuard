"""Generate the synthetic evaluation dataset — master §13.

Creates:
  data/synthetic/documents/{sops,batch_records,deviation_reports,historical_capa,maintenance_logs,environmental_logs}/*.pdf
  data/synthetic/ground_truth/investigations/*.json   (10+ investigation scenarios)

Each synthetic document explicitly states that it is FICTIONAL (master §13).
Run:  python scripts/generate_synthetic_data.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

import fitz

DATA = Path(__file__).resolve().parents[1] / "data" / "synthetic"
FICTION = (
    "FICTIONAL DATA — synthetic evaluation dataset (master §13). "
    "Not real clinical, patient, or manufacturing data."
)


def _make_pdf(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    doc.save(str(path))
    doc.close()
    return path


def _make_sop(n: int, title: str) -> str:
    return f"""SOP-{n:03d} — Standard Operating Procedure — Campaign C{n} — {title}

1. Purpose
   This SOP defines the {title} procedure for Campaign C{n}.

2. Scope
   Campaign C{n} manufacturing.

3. Responsibility
   Fictional.

4. Procedure
   Verify equipment is operational before filling. Ensure batch parameters
   match the SOP target values. Report deviations to QA (fictional).

{FICTION}
"""


def _make_deviation_report(n: int) -> str:
    day = 20 + n
    minute = 30 + n % 60
    return f"""Deviation report D-{n:03d}: deviation during Campaign C{n} at EQ-{n:02d} on 2026-11-{day:02d} 09:{minute:02d}:00; Batch B-{n:02d}.

Details:
  - Campaign: C{n}, Batch: B-{n:02d}, Equipment: EQ-{n:02d}
  - Timestamp: 2026-11-{day:02d} 09:{minute:02d}:00 UTC
  - Deviation observed during filling.

{FICTION}
"""


def _make_batch_record(n: int) -> str:
    return f"""Batch record B-{n:02d}: Campaign C{n} batch of 10,000 units, started 2026-11-2{n % 10}:00:00.

{FICTION}
"""


def _make_maintenance_log(n: int) -> str:
    day = 15 + n
    return f"""Maintenance log MAINT-{n:02d}: EQ-{n:02d} serviced on 2026-11-{day:02d}.

{FICTION}
"""


def _make_environmental_log(n: int) -> str:
    day = 10 + n
    return f"""Environmental monitoring log ENV-{n:02d}: Campaign C{n} environmental conditions recorded on 2026-11-{day:02d}.

{FICTION}
"""


def _make_historical_capa(n: int) -> str:
    return f"""CAPA record {n:03d}: Historical CAPA -{n:03d} — campaign C{n} — corrective action completed 2026-11.

{FICTION}
"""


def _scenarios() -> List[Dict]:
    scenarios = []
    for i in range(1, 11):
        scenarios.append({
            "scenario_id": f"S-{i:02d}",
            "title": f"Scenario {i}: deviation during Campaign C{i}",
            "documents": [
                f"documents/sops/SOP-{((i - 1) % 5) + 1:03d}.pdf",
                f"documents/deviation_reports/DEVIATION_REPORT_D-{((i - 1) % 5) + 1:03d}.pdf",
            ],
            "expected": {
                "timeline_events": 1,
                "hypotheses": 2,
                "capa_recommendations": 6,
            },
            "notes": (
                "Expected values for deterministic mode (master §8); qualitative "
                "differences possible (master §12: human expert assessment for RCA)."
            ),
        })
    return scenarios


def generate() -> None:
    # SOPs (≥5, master §13).
    for i in range(1, 6):
        _make_pdf(
            DATA / "documents" / "sops" / f"SOP-{i:03d}.pdf",
            _make_sop(i, f"Campaign C{i} — Production Control"),
        )
    # Batch records (≥3).
    for i in range(1, 4):
        _make_pdf(DATA / "documents" / "batch_records" / f"BATCH-{i:03d}.pdf", _make_batch_record(i))
    # Deviation reports (≥5 historical, master §13).
    for i in range(1, 6):
        _make_pdf(
            DATA / "documents" / "deviation_reports" / f"DEVIATION_REPORT_D-{i:03d}.pdf",
            _make_deviation_report(i),
        )
    # Historical CAPAs (≥3).
    for i in range(1, 4):
        _make_pdf(
            DATA / "documents" / "historical_capa" / f"CAPA-{i:03d}.pdf",
            _make_historical_capa(i),
        )
    # Maintenance logs (≥3).
    for i in range(1, 4):
        _make_pdf(
            DATA / "documents" / "maintenance_logs" / f"MAINTENANCE_LOG_M{i:02d}.pdf",
            _make_maintenance_log(i),
        )
    # Environmental logs (≥3).
    for i in range(1, 4):
        _make_pdf(
            DATA / "documents" / "environmental_logs" / f"ENVIRONMENTAL_LOG_E{i:02d}.pdf",
            _make_environmental_log(i),
        )
    # Investigation scenarios (≥10).
    out_dir = DATA / "ground_truth" / "investigations"
    out_dir.mkdir(parents=True, exist_ok=True)
    for s in _scenarios():
        (out_dir / f"{s['scenario_id']}.json").write_text(json.dumps(s, indent=2), encoding="utf-8")

    total_docs = sum(len(list(p.glob("*.pdf"))) for p in (DATA / "documents").glob("*"))
    print(f"Synthetic dataset generated in {DATA} — {total_docs} documents, {len(_scenarios())} scenarios")


if __name__ == "__main__":
    generate()
