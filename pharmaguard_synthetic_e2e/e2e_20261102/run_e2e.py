"""Large-scale synthetic E2E runner — uses the REAL FastAPI pipeline.

Usage (one process per level, env set before imports):
    python pharmaguard_synthetic_e2e/run_e2e.py --level medium --run-id <RUN_ID>

The caller sets PHARMAGUARD_DATA_DIR via --data-dir (or env). This script
never touches the production database. All artifacts are written to the
pharmaguard_synthetic_e2e directory.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

ARTIFACTS = Path(__file__).resolve().parent
SRC = ARTIFACTS.parents[1] / "src"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--level", choices=["medium", "large", "stress"], required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument("--data-dir", required=True)
    p.add_argument("--max-tokens", type=int, default=4000)
    p.add_argument("--reviews-per-level", type=int, default=5)
    return p.parse_args()


args = parse_args()

# --- Isolation MUST be established before any pharmaguard import -----------
os.environ["PHARMAGUARD_DATA_DIR"] = args.data_dir
os.environ["PHARMAGUARD_LLM_PROVIDER"] = "deterministic"  # no Ollama on this host; documented demo mode
os.environ["PHARMAGUARD_FALLBACK_TO_DETERMINISTIC"] = "true"
os.environ["PHARMAGUARD_ENVIRONMENT"] = "test"

sys.path.insert(0, str(SRC))
sys.path.insert(0, str(ARTIFACTS))

import generate_dataset as generator  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from pydantic import BaseModel  # noqa: E402
from sqlalchemy import text  # noqa: E402

from pharmaguard import api as pg_api  # noqa: E402
from pharmaguard.main import app  # noqa: E402
from pharmaguard.providers import HermesProxyProvider  # noqa: E402
from pharmaguard.storage.sqlite import ORMAuditEvent, session_scope  # noqa: E402

INV = pg_api.investiguations_router
PROD_MARK = "pharmaguard-ai/data/pharmaguard.db"


class ModelReview(BaseModel):
    summary: str
    strongest_hypothesis: str
    evidence_gap: str
    capa_priority: str
    confidence: str


def extract_json(raw: str) -> Dict[str, Any]:
    raw = raw.strip()
    if "<think>" in raw:
        raw = raw.split("</think>", 1)[-1].strip()
    if raw.startswith("```"):
        raw = raw.split("```", 2)[1]
        if raw.lower().startswith("json"):
            raw = raw[4:]
        raw = raw.rsplit("```", 1)[0]
    start, end = raw.find("{"), raw.rfind("}")
    return json.loads(raw[start:end + 1])


def routes(router, method: str = "POST", fragment: str = "") -> List[str]:
    return [r.path for r in router.routes
            if fragment in getattr(r, "path", "") and method in getattr(r, "methods", set())]


def call(client: TestClient, fragment: str, inv_id: str, method: str = "POST",
         body: Any = None, headers: Dict[str, str] | None = None):
    path = routes(INV, method, fragment)[0].replace("{investigation_id}", inv_id)
    t0 = time.time()
    if method == "POST":
        resp = client.post(path, json=body, headers=headers) if body is not None else client.post(path, headers=headers)
    else:
        resp = client.get(path, headers=headers)
    return resp, time.time() - t0


def db_paths() -> List[str]:
    with session_scope() as s:
        return [str(r[2]) for r in s.execute(text("PRAGMA database_list")).fetchall() if r[2]]


def isolation_check() -> Dict[str, Any]:
    paths = db_paths()
    bad = [p for p in paths if PROD_MARK in p.replace("\\", "/").lower()]
    return {"paths": paths, "production_connected": bool(bad),
            "expected_dir": args.data_dir.replace("\\", "/").lower()}


def audit_for(inv_id: str) -> Dict[str, Any]:
    with session_scope() as s:
        rows = (s.query(ORMAuditEvent).filter_by(entity_id=inv_id)
                .order_by(ORMAuditEvent.timestamp.asc()).all())
        return {
            "count": len(rows),
            "actions": [r.action for r in rows],
            "actors": sorted({r.actor_id for r in rows}),
            "approve_event": [r.action for r in rows if "approved" in (r.action or "")],
        }


def run_scenario(client: TestClient, sc: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {"scenario_id": sc["scenario_id"], "category": sc["category"],
                          "stages": [], "errors": []}
    doc_ids = sc["expected_relevant_document_ids"] + sc.get("noise_document_ids", [])
    # create uses POST on router root (no {investigation_id} placeholder)
    create_path = routes(INV, "POST")[0]
    t0 = time.time()
    r = client.post(create_path, json={
        "title": f"Synthetic E2E {sc['scenario_id']}",
        "description": "Large-scale synthetic E2E (fictional data)",
        "priority": 3,
        "document_ids": doc_ids,
        "equipment_ids": sc["expected_equipment_ids"],
        "batch_ids": sc["expected_batch_ids"],
    })
    out["create"] = {"status": r.status_code, "latency": time.time() - t0}
    if r.status_code != 200:
        out["errors"].append(f"create: {r.status_code} {r.text[:200]}")
        return out
    inv_id = r.json()["investigation_id"]
    out["investigation_id"] = inv_id

    r, lat = call(client, "documents", inv_id, body={"document_ids": doc_ids})
    out["associate"] = {"status": r.status_code, "latency": lat}

    stages = ["run-analysis", "run-retrieval", "run-historical", "run-timeline",
              "run-rca", "run-verify", "run-capa", "run-sop-consistency", "run-report"]
    for stage in stages:
        r, lat = call(client, stage, inv_id)
        rec = {"stage": stage, "http": r.status_code, "latency": round(lat, 3)}
        if r.status_code == 200:
            rec["status"] = r.json().get("status")
        else:
            rec["error"] = r.text[:300]
            out["errors"].append(f"{stage}: {r.status_code}")
        out["stages"].append(rec)

    r, lat = call(client, "artifacts", inv_id, method="GET")
    if r.status_code == 200:
        arts = r.json()
        out["artifacts"] = {
            "final_status": arts["investigation"]["status"],
            "timeline_events": len(arts["timeline_events"]),
            "timeline_values": [e.get("value") for e in arts["timeline_events"][:20]],
            "conflicts": sum(1 for e in arts["timeline_events"] if e.get("is_conflicting")),
            "hypotheses": len(arts["hypotheses"]),
            "hypothesis_statuses": [h.get("status") for h in arts["hypotheses"]],
            "capa": len(arts["capa_recommendations"]),
            "capa_statuses": [c.get("approval_status") for c in arts["capa_recommendations"]],
            "reports": [rp.get("status") for rp in arts["reports"]],
            "agent_output_ids": [o.get("agent_id") for o in arts["investigation"].get("agent_outputs", [])],
        }
        agent_outputs = arts["investigation"].get("agent_outputs", [])
        retrieval = next((o for o in agent_outputs if o.get("agent_id") == "retrieval_stage"), None)
        out["retrieval_evidence_ids"] = (retrieval or {}).get("data", {}).get("evidence_ids", [])
        rca = next((o for o in agent_outputs
                    if o.get("agent_id") == "root_cause_analysis_agent"), None)
        rca_data = (rca or {}).get("data", {}) or {}
        out["sufficiency"] = rca_data.get("evidence_sufficiency")
        out["no_deviation_detected"] = bool(rca_data.get("no_deviation_detected", False))
        out["insufficient_evidence"] = bool(rca_data.get("insufficient_evidence", False))
    else:
        out["errors"].append(f"artifacts: {r.status_code}")

    ev_path = routes(pg_api.evidence_router, "GET")[0]
    r = client.get(ev_path, params={"investigation_id": inv_id, "limit": 2000})
    if r.status_code == 200:
        evid = r.json()
        out["evidence_count"] = len(evid)
        out["evidence_doc_map"] = {e["evidence_id"]: e["document_id"] for e in evid}
        out["evidence_resolvable"] = bool(evid)
    else:
        out["errors"].append(f"evidence: {r.status_code}")

    # Governance
    r, _ = call(client, "submit-review", inv_id)
    out["submit_review"] = r.status_code
    r_ai, _ = call(client, "approve", inv_id,
                   headers={"X-Actor-Role": "system", "X-Actor-Id": "agent-e2e"})
    r_h, _ = call(client, "approve", inv_id,
                  headers={"X-Actor-Role": "qa_approver", "X-Actor-Id": "qa@synthetic.local"})
    r_c, _ = call(client, "close", inv_id,
                  headers={"X-Actor-Role": "qa_approver", "X-Actor-Id": "qa@synthetic.local"})
    out["governance"] = {"ai_approve": r_ai.status_code,
                         "human_approve": r_h.status_code,
                         "close": r_c.status_code,
                         "final_status": (r_c.json().get("status") if r_c.status_code == 200 else None)}
    out["audit"] = audit_for(inv_id)
    return out


def hermes_reviews(scenarios: List[Dict[str, Any]], results: List[Dict[str, Any]],
                   max_tokens: int, limit: int) -> List[Dict[str, Any]]:
    if limit <= 0:
        return []
    prov = HermesProxyProvider()
    reviews: List[Dict[str, Any]] = []
    try:
        catalog = prov.get_models()
        models = ["tencent/hy4-flash:free", "upstage/solar-mini4:free",
                  "stepfun/step-3.7-flash:free"]
        print("  Hermes katalog:", len(catalog), "model; free tersedia:",
              {m: (m in catalog) for m in models})
        chosen = [r for r in results if r.get("artifacts")][:limit]
        for res in chosen:
            arts = res["artifacts"]
            payload = {
                "scenario": res["scenario_id"],
                "timeline_values": arts["timeline_values"][:8],
                "conflicts": arts["conflicts"],
                "hypotheses": arts["hypothesis_statuses"],
                "capa_count": arts["capa"],
                "reports": arts["reports"],
            }
            messages = [
                {"role": "system", "content": (
                    "You are a GMP quality reviewer. Return ONLY a JSON object. "
                    "Required keys and TYPES: summary (string), strongest_hypothesis (string), "
                    "evidence_gap (string), capa_priority (string), confidence (string, exactly "
                    "one of low/medium/high). Every value MUST be a single string — NEVER an "
                    "array or object. If several points exist, join them into one string with '; '. "
                    "Do not invent facts; do not claim confirmed root cause.")},
                {"role": "user", "content": json.dumps(payload)},
            ]
            for model in models:
                if model not in catalog:
                    reviews.append({"scenario": res["scenario_id"], "model": model,
                                    "status": "NOT MEASURED", "note": "model not in catalog"})
                    continue
                rec: Dict[str, Any] = {"scenario": res["scenario_id"], "model": model,
                                       "max_tokens": max_tokens}
                try:
                    t0 = time.time()
                    raw = prov.chat(messages, model=model, max_tokens=max_tokens)
                    rec["latency"] = round(time.time() - t0, 3)
                    rec["content_len"] = len(raw)
                    if not raw.strip():
                        rec.update(status="FAIL", note="empty content (reasoning budget exhausted)")
                    else:
                        payload_json = extract_json(raw)
                        # Safe normalization ONLY for fields that must be strings:
                        # joining a list preserves every item (no information loss).
                        normalized = []
                        for key in ModelReview.model_fields:
                            value = payload_json.get(key)
                            if isinstance(value, list):
                                payload_json[key] = "; ".join(str(v) for v in value)
                                normalized.append(key)
                        parsed = ModelReview.model_validate(payload_json)
                        rec.update(status="PASS", confidence=parsed.confidence,
                                   summary=parsed.summary[:200],
                                   evidence_gap=parsed.evidence_gap[:200],
                                   pydantic_valid=True,
                                   normalized_fields=normalized)
                except Exception as exc:
                    rec.update(status="FAIL", note=f"{type(exc).__name__}: {str(exc)[:200]}")
                reviews.append(rec)
    finally:
        prov.close()
    return reviews


def main() -> int:
    print("=" * 70)
    print(f"LARGE-SCALE SYNTHETIC E2E — level={args.level} run={args.run_id}")
    print("=" * 70)
    print("data_dir:", args.data_dir)

    t0 = time.time()
    manifest = generator.generate(args.level, ARTIFACTS)
    gen_time = time.time() - t0
    iso = isolation_check()
    print("isolation:", iso)
    if iso["production_connected"]:
        print("FATAL: produksi terhubung — pengujian dihentikan.")
        return 2

    gt = json.loads((ARTIFACTS / "ground_truth.json").read_text(encoding="utf-8"))
    scenarios = gt["scenarios"]

    results: List[Dict[str, Any]] = []
    with TestClient(app) as client:
        print("\nE2E scenarios:", len(scenarios))
        for sc in scenarios:
            t0 = time.time()
            res = run_scenario(client, sc)
            res["total_latency"] = round(time.time() - t0, 3)
            results.append(res)
            arts = res.get("artifacts", {})
            print(f"  {sc['scenario_id']:26s} stages_ok="
                  f"{sum(1 for s in res['stages'] if s['http']==200)}/9 "
                  f"tl={arts.get('timeline_events','?')} hyp={arts.get('hypotheses','?')} "
                  f"capa={arts.get('capa','?')} gov={res.get('governance',{}).get('final_status')} "
                  f"({res['total_latency']}s)")
        out_existing = ARTIFACTS / f"e2e_results_{args.level}.json"
        if args.reviews_per_level == 0 and out_existing.is_file():
            old = json.loads(out_existing.read_text(encoding="utf-8"))
            reviews = old.get("hermes_reviews", [])
            print("\nHermes review: reused", len(reviews), "result from previous run")
        else:
            print("\nHermes review...")
            reviews = hermes_reviews(scenarios, results, args.max_tokens, args.reviews_per_level)

    payload = {
        "level": args.level,
        "run_id": args.run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "seed": generator.SEED,
        "data_dir": args.data_dir,
        "isolation": iso,
        "dataset": manifest,
        "ground_truth": gt,
        "generation_latency": round(gen_time, 3),
        "scenario_results": results,
        "hermes_reviews": reviews,
    }
    out = ARTIFACTS / f"e2e_results_{args.level}.json"
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nSaved:", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
