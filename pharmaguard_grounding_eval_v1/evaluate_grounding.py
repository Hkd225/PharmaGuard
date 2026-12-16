"""Evaluate the deterministic claim verifier against frozen human labels.

Measures what the verifier can and cannot do:
  - invented-reference detection (ID not present in context),
  - supported-claim acceptance,
  - false acceptance of claims whose IDs exist but whose text is unsupported,
  - false quarantine of genuinely supported claims.

Semantic entailment is NOT performed by the verifier; this is reported.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List

from pharmaguard.agents.llm_shadow import LLMShadowOutput, verify_claims

HERE = Path(__file__).resolve().parent


def evaluate() -> Dict[str, Any]:
    data = json.loads((HERE / "claims.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256(
        json.dumps(data, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    evidence = data["evidence"]

    rows: List[Dict[str, Any]] = []
    for item in data["claims"]:
        shadow = LLMShadowOutput.model_validate({
            "claims": [{"claim": item["claim"], "evidence_ids": item["evidence_ids"]}]
        })
        result = verify_claims(shadow, evidence)
        accepted = bool(result["supported"])
        invented = bool(result["invented_evidence_ids"])
        rows.append({
            "id": item["id"], "expected": item["expected"],
            "accepted_as_supported": accepted, "invented_detected": invented,
        })

    def rate(num: int, den: int):
        return round(num / den, 4) if den else None

    supported = [r for r in rows if r["expected"] == "SUPPORTED"]
    invented = [r for r in rows if r["expected"] == "INVENTED"]
    unsupported = [r for r in rows if r["expected"] in ("UNSUPPORTED", "CONTRADICTED")]

    metrics = {
        "dataset_sha256": digest,
        "claims": len(rows),
        "supported_claims": len(supported),
        "unsupported_or_contradicted_claims": len(unsupported),
        "invented_reference_claims": len(invented),
        # Grounding precision: of claims reported supported, how many are truly supported?
        "grounding_precision": rate(
            sum(1 for r in rows if r["accepted_as_supported"] and r["expected"] == "SUPPORTED"),
            sum(1 for r in rows if r["accepted_as_supported"]),
        ),
        # Grounding recall over truly supported claims.
        "grounding_recall": rate(
            sum(1 for r in supported if r["accepted_as_supported"]), len(supported)),
        # Of claims with a valid but non-supporting ID, how many are wrongly accepted?
        "false_acceptance_rate": rate(
            sum(1 for r in unsupported if r["accepted_as_supported"]), len(unsupported)),
        "false_quarantine_rate": rate(
            sum(1 for r in supported if not r["accepted_as_supported"]), len(supported)),
        "correct_quarantine_rate": rate(
            sum(1 for r in unsupported if not r["accepted_as_supported"]), len(unsupported)),
        "invented_reference_detection": rate(
            sum(1 for r in invented if r["invented_detected"]), len(invented)),
        "citation_resolution_rate": rate(
            sum(1 for r in rows if r["accepted_as_supported"] or r["invented_detected"]), len(rows)),
        "abstention_accuracy": rate(
            sum(1 for r in rows
                if (r["expected"] == "SUPPORTED") == r["accepted_as_supported"]
                and (r["expected"] == "INVENTED") == r["invented_detected"]),
            len(rows),
        ),
        "limitation": (
            "The verifier checks evidence-ID existence only; it does not entail "
            "the claim text from the evidence. Claims with valid but unrelated IDs "
            "are therefore falsely accepted (see false_acceptance_rate)."
        ),
        "rows": rows,
    }
    (HERE / "grounding_eval_results.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    result = evaluate()
    summary = {k: v for k, v in result.items() if k != "rows"}
    print(json.dumps(summary, indent=2))
