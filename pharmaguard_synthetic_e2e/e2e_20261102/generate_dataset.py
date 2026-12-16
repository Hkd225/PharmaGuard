"""Synthetic large-scale dataset generator for PharmaGuard E2E testing.

Uses ONLY the real ORM models / CRUD functions from pharmaguard.storage.sqlite.
No fictional tables or columns are created. No production database is read.

The caller MUST set PHARMAGUARD_DATA_DIR to an isolated temp directory before
importing this module (the storage engine is created at import time).

Seed is fixed (20261127) so every run reproduces the same dataset.
"""
from __future__ import annotations

import json
import random
import time
from pathlib import Path
from typing import Any, Dict, List

from pharmaguard.domain.enums import DocumentStatus, DocumentType
from pharmaguard.domain.ids import new_id, sha256_of
from pharmaguard.domain.models.document import Document, DocumentVersion
from pharmaguard.domain.models.document_chunk import DocumentChunk
from pharmaguard.domain.models.evidence import Evidence
from pharmaguard.domain.models.historical import HistoricalIncident
from pharmaguard.domain.models.investigation import Investigation
from pharmaguard.domain.models.timeline import TimelineEvent
from pharmaguard.ingestion.chunker import chunk_documents
from pharmaguard.storage.sqlite import (
    init_db,
    save_document,
    save_document_chunks,
    save_evidence,
    save_historical_incident,
    save_investigation,
    save_timeline_event,
    session_scope,
)

SEED = 20261102

LEVELS: Dict[str, Dict[str, int]] = {
    "medium": {"documents": 100, "events": 500, "batches": 30, "equipment": 10,
               "locations": 10, "sops": 20, "deviations": 30},
    "large": {"documents": 500, "events": 2500, "batches": 100, "equipment": 30,
              "locations": 20, "sops": 50, "deviations": 100},
    "stress": {"documents": 1000, "events": 5000, "batches": 200, "equipment": 50,
               "locations": 30, "sops": 100, "deviations": 200},
}

SCENARIO_SPECS: List[Dict[str, Any]] = [
    {"id": "S1_TEMP_EXCURSION", "category": "complete", "kind": "temperature",
     "symptom": "Sensor T-101 reported 28.4 C at 2026-11-02 10:05:00; limit is 25.0 C. Monitoring complete: full 24h period, all records reviewed.",
     "count": 3},
    {"id": "S2_EQUIPMENT_FAILURE", "category": "complete", "kind": "equipment",
     "symptom": "Sensor EQ-07 reported 31.2 C at 2026-11-02 11:20:00 during mixing. Monitoring complete: full 24h period, all records reviewed.",
     "count": 3},
    {"id": "S3_PROCEDURAL_DEVIATION", "category": "complete", "kind": "procedure",
     "symptom": "Batch B-114 was released without the documented line clearance check. Monitoring complete: full 24h period, all records reviewed.",
     "count": 4},
    {"id": "S4_MULTIPLE_FACTORS", "category": "complete", "kind": "multi",
     "symptom": "Deviation observed: Sensor T-204 reported 29.1 C at 2026-11-02 08:10:00 and EQ-03 was in maintenance. Monitoring complete: full 24h period, all records reviewed.",
     "count": 4},
    {"id": "S5_NORMAL_OPERATION", "category": "normal", "kind": "normal",
     "symptom": "Sensor T-301 reported 22.0 C at 2026-11-02 09:00:00; within 20-25 C. "
                "Monitoring complete: full 24h period, all records reviewed.",
     "count": 3},
    {"id": "S6_INCOMPLETE_EVIDENCE", "category": "incomplete", "kind": "incomplete",
     "symptom": "Sensor T-402 reported 27.5 C at 2026-11-02 07:30:00; calibration record unavailable.",
     "count": 1},
    {"id": "S7_CONFLICTING_EVIDENCE", "category": "conflicting", "kind": "conflict",
     "symptom": "Temperature readings disagree for the same timestamp on sensor T-101: 26.1 C and 29.3 C. Monitoring complete: full 24h period, all records reviewed.",
     "count": 3},
    {"id": "S8_HISTORICAL_RECURRENCE", "category": "historical", "kind": "historical",
     "symptom": "Deviation: Sensor T-101 reported 28.0 C at 2026-11-02 13:40:00; similar event existed before. Monitoring complete: full 24h period, all records reviewed.",
     "count": 3},
    {"id": "S9_NORMAL_PARTIAL_COVERAGE", "category": "incomplete", "kind": "partial_normal",
     "symptom": "Sensor T-501 reported 22.4 C at 2026-11-02 08:00:00; within 20-25 C. "
                "Monitoring partial: coverage period not confirmed.",
     "count": 2},
]

DOC_KINDS = [
    DocumentType.TEMPERATURE_LOG if hasattr(DocumentType, "TEMPERATURE_LOG") else DocumentType.ENVIRONMENTAL_LOG,
    DocumentType.MAINTENANCE_LOG,
    DocumentType.BATCH_RECORD,
    DocumentType.DEVIATION_REPORT,
    DocumentType.SOP,
    DocumentType.CAPA_RECORD,
    DocumentType.LAB_RECORD,
    DocumentType.OTHER,
]

NEUTRAL_TEMPLATES = [
    "Administrative log for {loc}. Routine record filed at {ts} by quality assistant.",
    "Training record for {sop}. Training completed at {ts}; attendance verified.",
    "Inventory note for {loc}. Materials received at {ts}; count reconciled.",
    "Document control record. Procedure {sop} reviewed at {ts}; no changes recorded.",
    "Equipment log for {eq}. Routine check completed at {ts}; status unchanged.",
]

TEMPLATES = [
    "Temperature monitoring log for {loc}. Sensor {sensor} reported {value} C at {ts}. "
    "Spec limit {limit} C. Operator recorded the deviation in batch {batch}.",
    "Calibration certificate for {eq}. Last calibration passed; reference sensor {sensor} "
    "reported {value} C at {ts} during verification at {loc}.",
    "Maintenance record for {eq}. Work order closed. Equipment operated at {value} C "
    "after service at {ts}; location {loc}.",
    "Deviation report {dev}. Event observed at {ts} on batch {batch}. Sensor {sensor} "
    "reported {value} C. Escalated to QA for investigation.",
    "SOP {sop} revision v1.0. Verify environmental conditions before release. "
    "Acceptable range is within {limit} C. Record all observations with timestamps.",
    "Batch manufacturing record {batch}. Step completed at {ts} using {eq}. "
    "Environmental observation: {sensor} reported {value} C. Line clearance verified.",
    "Quality control result for batch {batch}. Sample tested at {ts}; result within "
    "specification. Sensor {sensor} reported {value} C at {loc}.",
    "Warehouse monitoring log {loc}. Reading at {ts}: {sensor} reported {value} C. "
    "No action required when within {limit} C.",
    "Operator training record. Training completed before task; procedure {sop} "
    "reviewed. Observation logged at {ts} for batch {batch}.",
    "Audit trail entry at {ts}. User changed record for batch {batch}. "
    "Equipment {eq} status reviewed; sensor {sensor} reported {value} C.",
    "Cleaning and sanitation record for {eq}. Completed at {ts}. "
    "Environmental check: {sensor} reported {value} C at {loc}.",
    "Historical incident report. Similar temperature event was observed on {eq} "
    "at {ts}: {sensor} reported {value} C. Root cause not confirmed.",
]


def _hash(text: str) -> str:
    import hashlib
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _doc(rng: random.Random, doc_type: DocumentType, text: str, idx: int,
         approved: bool = False) -> Document:
    doc_id = new_id("DOC")
    version = "v1.0"
    name = f"SYN-{doc_type.value.upper()}-{idx:05d}.pdf"
    status = DocumentStatus.APPROVED if approved else DocumentStatus.DRAFT
    dv = DocumentVersion(
        document_id=doc_id,
        version=version,
        status=status,
        title=f"Synthetic {doc_type.value} {idx:05d}",
        doc_type=doc_type,
        source_path=f"synthetic/{name}",
        storage_path=f"synthetic/archive/{name}",
        sha256=_hash(text),
        byte_size=len(text.encode("utf-8")),
        page_count=1,
        section_count=1,
        approved_by="qa-approver@synthetic.local" if approved else None,
        approved_at=int(time.time()) if approved else None,
    )
    return Document(
        document_id=doc_id,
        name=name,
        title=dv.title,
        doc_type=doc_type,
        owner_role="qa_investigator",
        tags=["synthetic", "large-scale-e2e"],
        versions=[dv],
        status=status,
    )


def _persist_doc(session, doc: Document, text: str) -> List[str]:
    save_document(session, doc)
    chunks = chunk_documents(doc.document_id, doc.current_version.version, None, text)
    save_document_chunks(session, chunks)
    return [c.chunk_id for c in chunks]


def generate(level: str, artifact_dir: Path) -> Dict[str, Any]:
    targets = LEVELS[level]
    rng = random.Random(SEED + {"medium": 1, "large": 2, "stress": 3}[level])

    # Fresh DB per run — never reuse/append to a previous test database.
    from pharmaguard.domain.settings import get_settings
    db_path = Path(str(get_settings().sqlite_path))
    normalized = str(db_path).replace("\\", "/").lower()
    if not ("pharmaguard_synthetic_e2e" in normalized or "pharmaguard_reliability_shadow" in normalized or "pharmaguard_advanced_e2e" in normalized):
        raise RuntimeError(f"Refusing to reset a non-synthetic database: {db_path}")
    for suffix in ["", "-wal", "-shm"]:
        p = Path(str(db_path) + suffix)
        if p.is_file():
            p.unlink()
    init_db()

    batch_ids = [f"B-{i:04d}" for i in range(1, targets["batches"] + 1)]
    equipment_ids = [f"EQ-{i:02d}" for i in range(1, targets["equipment"] + 1)]
    locations = [f"WH-{i:02d}" for i in range(1, targets["locations"] + 1)]
    sop_ids = [f"SOP-{i:03d}" for i in range(1, targets["sops"] + 1)]
    deviation_ids = [f"D-{i:04d}" for i in range(1, targets["deviations"] + 1)]

    ground: Dict[str, Any] = {
        "seed": SEED, "dataset_date": "2026-11-02",
        "level": level,
        "schema_note": "Batch/Equipment have Pydantic models but NO dedicated SQLite table; "
                       "they are stored as ID references on Investigation. Counts reported as ID pools.",
        "batch_pool": batch_ids,
        "equipment_pool": equipment_ids,
        "location_pool": locations,
        "sop_pool": sop_ids,
        "scenarios": [],
    }
    manifest: Dict[str, Any] = {"level": level, "seed": SEED, "targets": targets,
                                "created": int(time.time()), "counts": {}}

    scenarios: List[Dict[str, Any]] = []
    created_docs = 0
    total_chunks = 0

    with session_scope() as session:
        # ---- Scenario documents (relevant + noise) -------------------------
        for spec in SCENARIO_SPECS:
            rel_doc_ids: List[str] = []
            rel_event_ids: List[str] = []
            scenario_times = []
            for k in range(spec["count"]):
                ts_epoch = 1793558400 + rng.randint(100, 80000) + k * 37
                if spec["kind"] == "conflict":
                    # Deliberately identical timestamp across sources so the
                    # timeline agent can detect the planted conflict.
                    ts_epoch = 1793558400 + 12345
                ts_text = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(ts_epoch))
                sensor = (
                    "T-101" if spec["kind"] in ("temperature", "historical", "conflict")
                    else "T-501" if spec["kind"] == "partial_normal"
                    else "T-301" if spec["kind"] == "normal"
                    else rng.choice(["T-204", "EQ-03", "T-402", "T-301"])
                )
                value = (
                    "28.4" if spec["kind"] in ("temperature", "historical")
                    else "22.0" if spec["kind"] == "normal"
                    else "22.4" if spec["kind"] == "partial_normal"
                    else "26.1"
                )
                if spec["kind"] == "conflict":
                    value = "26.1" if k % 2 == 0 else "29.3"
                vals = {
                    "loc": rng.choice(locations), "sensor": sensor, "value": value,
                    "ts": ts_text, "limit": "25.0", "batch": rng.choice(batch_ids),
                    "eq": rng.choice(equipment_ids), "dev": rng.choice(deviation_ids),
                    "sop": rng.choice(sop_ids),
                }
                # Avoid contaminating clean scenarios with random deviation words.
                append_template = spec["kind"] in (
                    "temperature", "equipment", "procedure", "multi", "historical", "conflict")
                text = spec["symptom"]
                if append_template:
                    text += " " + rng.choice(TEMPLATES).format(**vals)
                if spec["kind"] == "incomplete":
                    text = text.replace("Calibration", "Record unavailable")
                if spec["kind"] == "normal":
                    doc_type = DocumentType.ENVIRONMENTAL_LOG
                elif k == 0 and spec["kind"] in ("temperature", "procedure", "historical"):
                    doc_type = DocumentType.SOP
                else:
                    doc_type = rng.choice(DOC_KINDS)
                doc = _doc(rng, doc_type, text, created_docs, approved=(doc_type == DocumentType.SOP))
                chunk_ids = _persist_doc(session, doc, text)
                rel_doc_ids.append(doc.document_id)
                total_chunks += len(chunk_ids)
                created_docs += 1

                ev = TimelineEvent(
                    event_id=new_id("EVT"),
                    investigation_id="INV-GROUND-" + spec["id"],
                    event_type="deviation_observed",
                    description=f"{spec['id']} ground-truth event {k}: {sensor} {value} C",
                    event_time=ts_epoch,
                    source_ref=doc.document_id,
                    evidence_ids=[],
                    entity=sensor,
                    parameter="temperature",
                    value=float(value),
                    unit="C",
                    is_conflicting=(spec["kind"] == "conflict"),
                )
                save_timeline_event(session, ev)
                rel_event_ids.append(ev.event_id)
                scenario_times.append({"time": ts_epoch, "entity": sensor, "value": float(value)})

            scenarios.append({
                "scenario_id": spec["id"],
                "category": spec["category"],
                "expected_relevant_document_ids": rel_doc_ids,
                "expected_relevant_event_ids": rel_event_ids,
                "expected_batch_ids": [b for b in batch_ids if b in " ".join(rel_doc_ids)][:3] or batch_ids[:3],
                "expected_equipment_ids": equipment_ids[:3],
                "expected_sop_ids": sop_ids[:2],
                "expected_chronological_sequence": sorted(scenario_times, key=lambda x: x["time"]),
                "known_missing_evidence": (["calibration_record"] if spec["kind"] == "incomplete" else []),
                "known_conflicting_evidence": (rel_event_ids if spec["kind"] == "conflict" else []),
                "expected_outcome_category": spec["category"],
            })

            # Historical incident for recurrence scenario
            if spec["kind"] == "historical":
                hi = HistoricalIncident(
                    incident_id=new_id("HI"),
                    investigation_id="INV-GROUND-" + spec["id"],
                    title="Prior temperature excursion on T-101",
                    summary="Historical temperature excursion with sensor T-101; similarity only.",
                    root_cause=None,
                    date=1793472000,
                    equipment_ids=[equipment_ids[0]],
                    batch_numbers=[batch_ids[0]],
                    similarity_score=0.8,
                    similarity_note="NOT causation (synthetic ground truth)",
                )
                save_historical_incident(session, hi)

        ground["scenarios"] = scenarios

        # ---- Background documents up to target ----------------------------
        while created_docs < targets["documents"]:
            idx = created_docs
            doc_type = rng.choice(DOC_KINDS)
            vals = {
                "loc": rng.choice(locations), "sensor": rng.choice(["T-101", "T-204", "EQ-03", "T-402"]),
                "value": f"{rng.uniform(20.0, 29.5):.1f}",
                "ts": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(1793558400 + rng.randint(0, 900000))),
                "limit": "25.0", "batch": rng.choice(batch_ids), "eq": rng.choice(equipment_ids),
                "dev": rng.choice(deviation_ids), "sop": rng.choice(sop_ids),
            }
            text = rng.choice(NEUTRAL_TEMPLATES).format(**vals)
            approved = doc_type == DocumentType.SOP and rng.random() < 0.6
            doc = _doc(rng, doc_type, text, idx, approved=approved)
            chunk_ids = _persist_doc(session, doc, text)
            total_chunks += len(chunk_ids)
            created_docs += 1
            # controlled noise: exact duplicate, near duplicate, irrelevant
            if rng.random() < 0.04:
                dup = _doc(rng, doc_type, text, created_docs)
                _persist_doc(session, dup, text)
                created_docs += 1
                total_chunks += len(chunk_ids)
            if rng.random() < 0.03:
                junk = _doc(rng, DocumentType.OTHER,
                            "Administrative note. Unrelated to manufacturing. Reference " + new_id("X"),
                            created_docs)
                _persist_doc(session, junk, junk.versions[0].title)
                created_docs += 1

        # ---- Background investigations to own bulk events/evidence --------
        n_bg = max(1, targets["events"] // 25)
        bg_ids: List[str] = []
        for i in range(n_bg):
            inv = Investigation(
                investigation_id=new_id("INV"),
                title=f"Synthetic background investigation {i}",
                description="Synthetic large-scale E2E corpus owner (fictional).",
                status="closed",
                batch_ids=[rng.choice(batch_ids)],
                equipment_ids=[rng.choice(equipment_ids)],
            )
            save_investigation(session, inv)
            bg_ids.append(inv.investigation_id)

        # ---- Bulk timeline events -----------------------------------------
        events_created = 0
        while events_created < targets["events"]:
            inv_id = rng.choice(bg_ids)
            epoch = 1793558400 + rng.randint(0, 900000)
            entity = rng.choice(["T-101", "T-204", "EQ-03", "T-402", "T-301"])
            value = round(rng.uniform(20.0, 30.0), 1)
            is_conflict = events_created % 97 == 0
            ev = TimelineEvent(
                event_id=new_id("EVT"),
                investigation_id=inv_id,
                event_type=rng.choice(["evidence_collected", "deviation_observed", "alert_received"]),
                description=f"Synthetic event {events_created}: {entity} reported {value} C",
                event_time=None if events_created % 89 == 0 else epoch,
                entity=entity,
                parameter="temperature",
                value=value if events_created % 7 else None,
                unit="C" if events_created % 7 else None,
                is_conflicting=is_conflict,
            )
            save_timeline_event(session, ev)
            events_created += 1

        # ---- Bulk evidence -------------------------------------------------
        evidence_target = max(20, targets["documents"] // 2)
        for i in range(evidence_target):
            seed_doc = _doc(rng, DocumentType.OTHER, "Synthetic evidence locator", i)
            ev = Evidence(
                evidence_id=new_id("EV"),
                investigation_id=rng.choice(bg_ids),
                document_id=seed_doc.document_id,
                document_version="v1.0",
                exact_quote=f"synthetic evidence quote {i}",
            )
            save_evidence(session, ev)

    # Attach controlled noise documents to each scenario so retrieval is
    # genuinely tested against irrelevant content (not only relevant docs).
    from pharmaguard.storage.sqlite import list_documents
    with session_scope() as s:
        all_ids = [d.document_id for d in list_documents(s, limit=10000)]
    scenario_ids = set()
    for sc in ground["scenarios"]:
        scenario_ids.update(sc["expected_relevant_document_ids"])
    for sc in ground["scenarios"]:
        rel = set(sc["expected_relevant_document_ids"])
        # Noise must be genuinely irrelevant: never borrow another scenario's
        # deviation documents (that would contaminate the tested case).
        pool = [d for d in all_ids if d not in scenario_ids]
        rng.shuffle(pool)
        sc["noise_document_ids"] = pool[:min(8, len(pool))]

    from sqlalchemy import text
    actual: Dict[str, int] = {}
    with session_scope() as s:
        for table in ["documents", "document_versions", "document_chunks", "investigations",
                      "timeline_events", "evidence", "historical_incidents", "audit_events"]:
            try:
                actual[table] = int(s.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar() or 0)
            except Exception:
                actual[table] = -1
    manifest["counts"] = actual
    manifest["declared_pools"] = {
        "batch_ids": len(batch_ids),
        "equipment_ids": len(equipment_ids),
        "locations": len(locations),
        "sop_ids": len(sop_ids),
        "deviation_ids": len(deviation_ids),
    }

    artifact_dir.mkdir(parents=True, exist_ok=True)
    gt_text = json.dumps(ground, indent=2, ensure_ascii=False)
    (artifact_dir / "ground_truth.json").write_text(gt_text, encoding="utf-8")
    (artifact_dir / f"ground_truth_{level}.json").write_text(gt_text, encoding="utf-8")
    (artifact_dir / f"dataset_manifest_{level}.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest
