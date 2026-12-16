"""Real LLM shadow integration (Hermes proxy) for PharmaGuard agents.

Shadow Mode: the deterministic pipeline remains authoritative. The LLM receives
the same input + evidence, returns a structured alternative, and the result is
stored separately for evaluation. Shadow output never changes operational state,
evidence sufficiency, governance, approval, or audit.
"""
from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, List, Optional, Sequence

from pydantic import BaseModel, Field

from .common import extract_keywords


class LLMShadowOutput(BaseModel):
    """Validated structured shadow output. Free-form content goes to `extra`."""

    summary: str = ""
    findings: List[str] = Field(default_factory=list)
    evidence_ids: List[str] = Field(default_factory=list)
    supporting_evidence_ids: List[str] = Field(default_factory=list)
    contradicting_evidence_ids: List[str] = Field(default_factory=list)
    confidence: str = "unknown"
    limitations: List[str] = Field(default_factory=list)
    claims: List[Dict[str, Any]] = Field(default_factory=list)
    model_config = {"extra": "allow"}


def collect_evidence_ids(obj: Any, _depth: int = 0) -> List[str]:
    """Collect EV-*/CH-* ids actually present in the input payload."""
    found: List[str] = []
    if _depth > 6:
        return found
    if isinstance(obj, str):
        if obj.startswith("EV-") or obj.startswith("CH-"):
            found.append(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            found.extend(collect_evidence_ids(v, _depth + 1))
    elif isinstance(obj, (list, tuple, set)):
        for v in obj:
            found.extend(collect_evidence_ids(v, _depth + 1))
    elif isinstance(obj, BaseModel):
        found.extend(collect_evidence_ids(obj.model_dump(), _depth + 1))
    return found


def extract_json(raw: str) -> dict:
    raw = (raw or "").strip()
    if "<think>" in raw:
        raw = raw.split("</think>", 1)[-1].strip()
    if raw.startswith("```"):
        raw = raw.split("```", 2)[1]
        if raw.lower().startswith("json"):
            raw = raw[4:]
        raw = raw.rsplit("```", 1)[0]
    start, end = raw.find("{"), raw.rfind("}")
    return json.loads(raw[start:end + 1])


def collect_evidence_map(obj: Any, _depth: int = 0) -> Dict[str, str]:
    """Map EV-*/CH-* ids to their text content when discoverable."""
    out: Dict[str, str] = {}
    if _depth > 6:
        return out
    if isinstance(obj, dict):
        eid = obj.get("evidence_id") or obj.get("chunk_id")
        txt = obj.get("exact_quote") or obj.get("text") or obj.get("source_hash") or ""
        if isinstance(eid, str) and (eid.startswith("EV-") or eid.startswith("CH-")):
            out[eid] = str(txt)
        for v in obj.values():
            out.update(collect_evidence_map(v, _depth + 1))
    elif isinstance(obj, (list, tuple, set)):
        for v in obj:
            out.update(collect_evidence_map(v, _depth + 1))
    elif isinstance(obj, BaseModel):
        out.update(collect_evidence_map(obj.model_dump(), _depth + 1))
    return out


_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")


def _numeric_mismatch(claim_text: str, evidence_texts: List[str]) -> bool:
    """A numeric claim whose numbers appear in none of its cited evidence.

    Only applied when the cited evidence text is available; an empty quote
    cannot prove a mismatch.
    """
    texts = [t for t in evidence_texts if t]
    if not texts:
        return False
    claim_numbers = set(_NUMBER_RE.findall(claim_text or ""))
    if not claim_numbers:
        return False
    evidence_numbers: set = set()
    for t in texts:
        evidence_numbers.update(_NUMBER_RE.findall(t))
    return not (claim_numbers & evidence_numbers)


def verify_claims(shadow: LLMShadowOutput, evidence_map: Dict[str, str]) -> Dict[str, Any]:
    """Separate supported / contradicted / unsupported / invented claims."""
    supported: List[str] = []
    unsupported: List[str] = []
    invented: List[str] = []
    reasons: List[str] = []
    known = set(evidence_map)
    claims = shadow.claims or [
        {"claim": c, "evidence_ids": []} for c in shadow.findings
    ]
    for claim in claims:
        text = str(claim.get("claim") or claim.get("text") or "")
        ids = [str(x) for x in (claim.get("evidence_ids") or claim.get("supporting_evidence_ids") or [])]
        bad = [i for i in ids if i not in known]
        good = [i for i in ids if i in known]
        invented.extend(bad)
        if good and _numeric_mismatch(text, [evidence_map[i] for i in good]):
            unsupported.append(text)
            reasons.append(f"{text[:60]}: numeric value not present in cited evidence")
        elif good and not bad:
            supported.append(text)
        elif good:
            supported.append(text + " (with invented ids quarantined)")
        else:
            unsupported.append(text)
    return {
        "supported": supported,
        "unsupported": unsupported,
        "invented_evidence_ids": sorted(set(invented)),
        "quarantine_reasons": reasons,
        "quarantined": bool(invented) or bool(unsupported),
    }


def run_llm_shadow(
    llm: Any,
    agent_name: str,
    output_type: str,
    input_payload: Dict[str, Any],
    official_output: Dict[str, Any],
    *,
    schema_hint: str = "",
    max_tokens: int = 2000,
) -> Dict[str, Any]:
    """Call the real LLM provider (`self.llm`) and validate a shadow output.

    Never raises into the workflow; never mutates official output. Records
    grounding (evidence ids supplied vs invented) for evaluation.
    """
    record: Dict[str, Any] = {
        "agent_name": agent_name,
        "output_type": output_type,
        "model": getattr(llm, "model", None),
        "called": False,
        "valid_json": False,
        "pydantic_valid": False,
        "grounding": {},
        "latency": None,
        "error": None,
    }
    if llm is None:
        record["error"] = "no llm provider"
        return record

    known_ids = sorted(set(collect_evidence_ids(input_payload) + collect_evidence_ids(official_output)))
    user_payload = {
        "agent": agent_name,
        "output_type": output_type,
        "schema_hint": schema_hint,
        "required_json_keys": list(LLMShadowOutput.model_fields.keys()),
        "instruction": (
            "Analyze ONLY the provided input and evidence. Return ONLY a JSON object. "
            "Every field MUST be a string except findings/supporting_evidence_ids/"
            "contradicting_evidence_ids/limitations which are arrays of strings. "
            "evidence_ids must only reference ids present in the input. "
            "Do NOT invent evidence. Do NOT claim confirmed root cause unless the "
            "input evidence explicitly supports it. Do NOT propose approval."
        ),
        "input": input_payload,
        "official_deterministic_output_for_context": official_output,
    }
    messages = [
        {"role": "system", "content": (
            "You are a careful GMP investigation analyst in Shadow Mode. "
            "Your output is for evaluation only and is never applied to operational state. "
            "Return valid JSON; strings must be strings; arrays must be arrays.")},
        {"role": "user", "content": json.dumps(user_payload, default=str, ensure_ascii=False)[:24000]},
    ]
    t0 = time.time()
    try:
        raw = llm.chat(messages, max_tokens=max_tokens)
        record["called"] = True
        parsed = extract_json(raw)
        record["valid_json"] = True
        shadow = LLMShadowOutput.model_validate(parsed)
        record["pydantic_valid"] = True
        cited = shadow.evidence_ids + shadow.supporting_evidence_ids + shadow.contradicting_evidence_ids
        known = set(known_ids)
        grounded = [e for e in cited if e in known]
        invented = [e for e in cited if e not in known]
        record["grounding"] = {
            "known_evidence_count": len(known_ids),
            "cited_count": len(cited),
            "grounded_count": len(grounded),
            "invented_evidence_ids": sorted(set(invented)),
            "fully_grounded": not invented,
        }
        evidence_map = (
            collect_evidence_map(input_payload) | collect_evidence_map(official_output)
        )
        record["grounding"]["claim_verification"] = verify_claims(shadow, evidence_map)
        record["grounding"]["supported"] = record["grounding"]["claim_verification"]["supported"]
        record["grounding"]["unsupported"] = record["grounding"]["claim_verification"]["unsupported"]
        record["shadow"] = shadow.model_dump()
    except Exception as exc:
        record["error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
    record["latency"] = round(time.time() - t0, 3)
    return record
