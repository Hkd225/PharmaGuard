"""Build a frozen, reproducible retrieval benchmark (seed 20261128).

Core documents/queries/ground truth are written once and hashed. Later runs
must verify the hashes before comparing baseline and post-fix results.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List

SEED = 20261128
HERE = Path(__file__).resolve().parent
CHUNK_SIZE = 800
OVERLAP = 100

SCENARIOS = [
    {"id": "S1_TEMP_EXCURSION", "terms": "temperature excursion storage sensor T-101 limit",
     "facts": "Sensor T-101 reported 28.4 C at 2026-11-21 10:05:00. Storage limit is 25.0 C."},
    {"id": "S2_EQUIPMENT_FAILURE", "terms": "equipment failure mixer calibration EQ-07",
     "facts": "Mixer EQ-07 reported 31.2 C during batch run; calibration overdue."},
    {"id": "S3_PROCEDURAL_DEVIATION", "terms": "line clearance batch record operator training SOP",
     "facts": "Batch B-114 released without documented line clearance verification."},
    {"id": "S4_MULTIPLE_FACTORS", "terms": "temperature equipment maintenance combined deviation",
     "facts": "Sensor T-204 reported 29.1 C while EQ-03 was in maintenance."},
    {"id": "S5_NORMAL_OPERATION", "terms": "within specification monitoring complete normal",
     "facts": "Sensor T-301 reported 22.0 C within 20-25 C. Monitoring complete: full 24h period."},
    {"id": "S6_INCOMPLETE_EVIDENCE", "terms": "unavailable calibration record missing",
     "facts": "Sensor T-402 reported 27.5 C; calibration record unavailable."},
    {"id": "S7_CONFLICTING_EVIDENCE", "terms": "conflicting readings same timestamp sensor",
     "facts": "Sensor T-101 reported 26.1 C and 29.3 C at the same timestamp."},
    {"id": "S8_HISTORICAL_RECURRENCE", "terms": "historical incident similar prior deviation",
     "facts": "Prior deviation on sensor T-101 recorded in historical incident report."},
    {"id": "S9_NORMAL_PARTIAL_COVERAGE", "terms": "partial coverage period not confirmed",
     "facts": "Sensor T-501 reported 22.4 C; monitoring partial, coverage period not confirmed."},
]

DISTRACTOR_TEXTS = [
    "Administrative circular. Quarterly meeting notes and attendees. No process data.",
    "Training roster for general GMP refresher course. Signatures filed separately.",
    "Warehouse inventory count for packaging material. No environmental readings recorded.",
    "Archive index of obsolete document titles. Superseded versions retained for traceability.",
    "Equipment cleanup checklist. Routine activity with no measurement values.",
    "Quality newsletter. Summary of regulatory updates for awareness only.",
]


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def chunk_ids(doc_id: str) -> List[str]:
    return [f"CH-{sha256_text(f'{doc_id}|{i}')[:12].upper()}" for i in range(3)]


def build() -> Dict[str, Any]:
    documents: List[Dict[str, Any]] = []
    queries: List[Dict[str, Any]] = []
    ground: List[Dict[str, Any]] = []
    events: List[Dict[str, Any]] = []

    for si, spec in enumerate(SCENARIOS):
        core_ids: List[str] = []
        for k in range(3):
            doc_id = f"CORE-{spec['id']}-{k}"
            text = (
                f"{spec['id']} — {spec['facts']} "
                f"Keywords: {spec['terms']}. "
                f"Source record {k} for scenario {spec['id']}. "
                + ("Additional context: " + spec["facts"] + " " * 20) * 4
            )
            documents.append({
                "document_id": doc_id,
                "name": f"{spec['id']}-{k}.pdf",
                "title": f"{spec['id']} core record {k}",
                "doc_type": "environmental_log" if k == 0 else "other",
                "text": text,
                "scenario_id": spec["id"],
                "core": True,
                "levels": ["medium", "large", "stress"],
            })
            core_ids.append(doc_id)
        qid = f"Q-{spec['id']}"
        queries.append({
            "query_id": qid,
            "query_text": spec["terms"],
            "scenario_id": spec["id"],
        })
        ground.append({
            "query_id": qid,
            "scenario_id": spec["id"],
            "expected_relevant_document_ids": core_ids,
            "expected_relevant_chunk_ids": [cid for d in core_ids for cid in chunk_ids(d)],
            "expected_event_ids": [f"EV-{spec['id']}-{i}" for i in range(2)],
            "relevance_grade": 1,
            "reason": f"Core documents for {spec['id']} contain the scenario facts",
        })
        events.append({
            "event_id": f"EV-{spec['id']}-0",
            "scenario_id": spec["id"],
            "description": spec["facts"],
        })

    # Distractors: added on top of core; never replace core documents.
    idx = 0
    core_total = sum(1 for d in documents if d["core"])
    for level, target in [("medium", 100), ("large", 500), ("stress", 1000)]:
        need = target - core_total
        for i in range(need):
            doc_id = f"DIST-{level}-{i:04d}"
            base = DISTRACTOR_TEXTS[idx % len(DISTRACTOR_TEXTS)]
            idx += 1
            documents.append({
                "document_id": doc_id,
                "name": f"distractor-{i:04d}.pdf",
                "title": f"Unrelated record {i:04d}",
                "doc_type": "other",
                "text": base + f" Reference {doc_id}.",
                "scenario_id": None,
                "core": False,
                "levels": [level],
            })

    manifest = {
        "seed": SEED,
        "chunk_size": CHUNK_SIZE,
        "overlap": OVERLAP,
        "core_documents": sum(1 for d in documents if d["core"]),
        "queries": len(queries),
        "levels": {
            level: sum(1 for d in documents if level in d["levels"])
            for level in ("medium", "large", "stress")
        },
        "note": "Core data frozen; distractors only added per level.",
    }

    core_payload = json.dumps(
        {"documents": [d for d in documents if d["core"]], "queries": queries,
         "ground_truth": ground, "events": events, "manifest": manifest},
        sort_keys=True, ensure_ascii=False,
    )
    hashes = {
        "core_dataset_sha256": sha256_text(core_payload),
        "ground_truth_sha256": sha256_text(json.dumps(ground, sort_keys=True, ensure_ascii=False)),
        "queries_sha256": sha256_text(json.dumps(queries, sort_keys=True, ensure_ascii=False)),
    }

    (HERE / "documents.json").write_text(json.dumps(documents, indent=2, ensure_ascii=False), encoding="utf-8")
    (HERE / "events.json").write_text(json.dumps(events, indent=2, ensure_ascii=False), encoding="utf-8")
    (HERE / "queries.json").write_text(json.dumps(queries, indent=2, ensure_ascii=False), encoding="utf-8")
    (HERE / "ground_truth.json").write_text(json.dumps(ground, indent=2, ensure_ascii=False), encoding="utf-8")
    (HERE / "benchmark_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    (HERE / "dataset_hashes.json").write_text(json.dumps(hashes, indent=2), encoding="utf-8")
    (HERE / "README.md").write_text(
        "# Controlled retrieval benchmark v1\n\n"
        f"Seed `{SEED}`. Core documents/queries/ground truth are frozen and hashed in "
        "`dataset_hashes.json`. Distractors are added per level (100/500/1000) without "
        "changing core data. Run `verify_hashes.py` before every comparison.\n",
        encoding="utf-8",
    )
    print("benchmark built:", manifest)
    print("hashes:", hashes)
    return manifest


if __name__ == "__main__":
    build()
