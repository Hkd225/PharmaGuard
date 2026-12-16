"""EvaluationRunner — master §8 (benchmark runner, deterministic mode).

Runs the synthetic scenarios (master §13) through the real API in
deterministic mode (master §7: no external LLM), measures the metric set in
`evaluation/metrics.py` (master §12), and produces an evaluation report.

Run:
    python -c "from pharmaguard.evaluation.evaluator import EvaluationRunner; print(EvaluationRunner().run_all()['summary'])"
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi.testclient import TestClient

from pharmaguard import api as pharmaguard_api


def _router_named(substring: str):
    """Resolve a router attribute from the api package by substring (no spelling assumptions)."""
    for name in dir(pharmaguard_api):
        if substring in name and name.endswith("router"):
            return getattr(pharmaguard_api, name)
    raise AssertionError(f"no router containing {substring!r}")

from pharmaguard.main import app
from pharmaguard.storage.sqlite import get_investigation, init_db, list_evidence, session_scope
from .dataset import load_synthetic_dataset
from .metrics import (
    capa_recommendation_quality,
    evidence_coverage,
    evidence_quote_correctness,
    rca_quality,
    workflow_completion_rate,
)


def _routes(router, method: str = "POST", fragment: str = ""):
    return [
        r.path
        for r in router.routes
        if fragment in getattr(r, "path", "") and method in getattr(r, "methods", set())
    ]


class EvaluationRunner:
    """Master §8: reproducible evaluation over the synthetic dataset."""

    def __init__(self):
        init_db()
        self.client = TestClient(app)
        self.dataset = load_synthetic_dataset()
        self.scenario_results: List[Dict[str, Any]] = []

    # ------------------------------------------------------------------
    # Scenario execution
    # ------------------------------------------------------------------
    def run_scenario(self, scenario: Dict[str, Any]) -> Dict[str, Any]:
        t0 = time.time()
        inv_id, final_status, timeline, hypotheses, capas = self._run_scenario_inner(scenario)
        metrics: Dict[str, Any] = {
            "scenario_id": scenario["scenario_id"],
            "investigation_id": inv_id,
            "documents": len(scenario["documents"]),
            "workflow_completed": final_status == "report_generation",
            "timeline_events": len(timeline),
            "hypotheses": len(hypotheses),
            "hypotheses_candidate": all(h.get("status") == "candidate" for h in hypotheses),
            "capa_recommendations": len(capas),
            "all_capa_proposed": all(c.get("approval_status") == "proposed" for c in capas),
            "evidence_coverage": evidence_coverage(hypotheses),
            "contradictory_evidence_present": any(h.get("contradicting_evidence_ids") for h in hypotheses),
            "rca_quality": rca_quality(
                hypotheses, [e for h in hypotheses for e in h.get("supporting_evidence_ids", [])]
            ),
            "capa_recommendation_quality": capa_recommendation_quality(capas),
            "sop_consistency_status": self._sop_consistency_status(inv_id),
            "duration_seconds": round(time.time() - t0, 3),
        }
        with session_scope() as session:
            metrics["evidence_quote_correctness"] = evidence_quote_correctness(
                list_evidence(session, inv_id)
            )
        return metrics

    def _run_scenario_inner(
        self, scenario: Dict[str, Any]
    ) -> Tuple[str, Optional[str], List, List, List]:
        upload_path = _routes(_router_named("documents"), "POST")[0]

        # 1. Upload synthetic documents (master §13: fictional).
        uploaded_ids: List[str] = []
        for rel in scenario["documents"]:
            data = (self.dataset["root"] / rel).read_bytes()
            resp = self.client.post(
                upload_path,
                files={"file": (rel.rsplit("/", 1)[-1], data, "application/pdf")},
            )
            assert resp.status_code == 200, resp.text
            uploaded_ids.append(resp.json()["document_id"])

        # 2. Create investigation.
        create_path = [
            p for p in _routes(_router_named("invest"), "POST") if "{" not in p
        ][0]
        resp = self.client.post(create_path, json={
            "title": scenario["title"] + " (synthetic, fictional — master §8/§13)",
            "description": scenario["title"],
            "priority": 3,
            "document_ids": uploaded_ids,
        })
        assert resp.status_code == 200, resp.text
        inv_id = resp.json()["investigation_id"]

        # 3. Associate documents (master §5: → DOCUMENT_COLLECTION).
        assoc_path = _routes(_router_named("invest"), "POST", "documents")[0].replace(
            "{investigation_id}", inv_id
        )
        resp = self.client.post(assoc_path, json={"document_ids": uploaded_ids})
        assert resp.status_code == 200, resp.text

        # 4. Run stages (master §5).
        final_status = None
        for fragment in (
            "run-analysis", "run-retrieval", "run-historical", "run-timeline",
            "run-rca", "run-verify", "run-capa", "run-sop-consistency", "run-report",
        ):
            path = _routes(_router_named("invest"), "POST", fragment)[0].replace(
                "{investigation_id}", inv_id
            )
            r = self.client.post(path)
            if r.status_code != 200:
                break
            final_status = r.json().get("status")

        # 5. Artifacts.
        arts_path = _routes(_router_named("invest"), "GET", "artifacts")[0].replace(
            "{investigation_id}", inv_id
        )
        arts = self.client.get(arts_path).json()
        return (
            inv_id,
            final_status,
            arts.get("timeline_events", []),
            arts.get("hypotheses", []),
            arts.get("capa_recommendations", []),
        )

    def _sop_consistency_status(self, inv_id: str) -> Optional[str]:
        with session_scope() as session:
            inv = get_investigation(session, inv_id)
            if inv is None:
                return None
            for out in inv.agent_outputs:
                if out.output_type == "sop_consistency":
                    return out.data.get("status")
            return None

    # ------------------------------------------------------------------
    def run_all(self) -> Dict[str, Any]:
        for scenario in self.dataset["scenarios"]:
            self.scenario_results.append(self.run_scenario(scenario))
        durations = [r["duration_seconds"] for r in self.scenario_results]
        expected_vs_actual = [
            {
                "scenario": r["scenario_id"],
                "expected": next(
                    (s["expected"] for s in self.dataset["scenarios"] if s["scenario_id"] == r["scenario_id"]),
                    {},
                ),
                "actual": {
                    "hypotheses": r["hypotheses"],
                    "timeline_events": r["timeline_events"],
                    "capa_recommendations": r["capa_recommendations"],
                },
            }
            for r in self.scenario_results
        ]
        summary = {
            "scenarios": len(self.scenario_results),
            "workflow_completion_rate": workflow_completion_rate(self.scenario_results),
            "avg_duration_seconds": round(sum(durations) / max(1, len(durations)), 3),
            "expected_vs_actual": expected_vs_actual,
        }
        return {"summary": summary, "scenarios": self.scenario_results}

    def save_report(self, path: Path, report: Dict[str, Any]) -> None:
        path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
