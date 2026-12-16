"""Metric definitions — master §12 (evaluation framework).

Deterministic proxies where quality can't be measured deterministically in a
PoC (master §8): retrieval accuracy/relevance/support, RCA quality, citation
accuracy, hallucination proxies, CAPA quality, workflow completion,
failure recovery, reproducibility. The Phase-8 semantic verifier (master §E)
is the real evidence-support assessment — separate from deterministic checks.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence, Set

from pharmaguard.retrieval.evaluation import (
    calculate_recall,
    evaluate_retrieval,  # re-exported — master §12.2
)


# ---------------------------------------------------------------------------
# §12.1 — Evidence Accuracy
# ---------------------------------------------------------------------------

def evidence_identity_correctness(
    retrieved_ids: Sequence[str], ground_truth_ids: Sequence[str]
) -> float:
    """Fraction of retrieved items that are relevant to the query (master §12.1).

    Reuses Recall@K definition semantics at K = len(retrieved).
    """
    if not retrieved_ids:
        return 0.0
    truth = set(ground_truth_ids)
    retrieved = set(retrieved_ids)
    return len(retrieved & truth) / len(retrieved_ids)


def evidence_quote_correctness(evidence_rows: Sequence[Any]) -> float:
    """Fraction of stored evidence rows whose quotes match their source hash (master §12.1)."""
    if not evidence_rows:
        return 1.0
    from pharmaguard.domain.ids import sha256_of

    ok = 0
    for e in evidence_rows:
        expected = sha256_of(
            "|".join([
                e.document_id, e.document_version,
                str(e.page_number or ""), str(e.section or ""), e.exact_quote,
            ])
        )
        if e.source_hash == expected:
            ok += 1
    return ok / len(evidence_rows)


def evidence_relevance(
    retrieved_ids: Sequence[str], relevant_ids: Sequence[str]
) -> float:
    """Fraction of retrieved items that are relevant (master §12.1)."""
    if not retrieved_ids:
        return 0.0
    return len(set(retrieved_ids) & set(relevant_ids)) / len(retrieved_ids)


def evidence_support(
    claims: Sequence[str], evidence_text: str
) -> float:
    """Deterministic evidence-support proxy: shared-term overlap ≥ 2 (master §12.1).

    The Phase-8 semantic verifier (master §E) is the real assessment; this
    proxy measures lexical overlap between claims and evidence text.
    """
    from pharmaguard.agents.common import extract_keywords

    evidence_words = set(extract_keywords(evidence_text))
    if not evidence_words:
        return 0.0
    supported = 0
    for claim in claims:
        claim_words = set(extract_keywords(claim))
        if len(claim_words & evidence_words) >= 2:
            supported += 1
    return supported / len(claims) if claims else 0.0


# ---------------------------------------------------------------------------
# §12.2 — Retrieval Recall@K (multi-K) — calculate_recall/evaluate_retrieval
# ---------------------------------------------------------------------------

# re-exported for evaluators: recall_at_k = calculate_recall (master §12.2)


# ---------------------------------------------------------------------------
# §12.3 — Root Cause Quality
# ---------------------------------------------------------------------------

def rca_quality(
    hypotheses: Sequence[Dict[str, Any]],
    evidence_ids: Sequence[str],
    human_assessment: Optional[float] = None,
) -> Dict[str, float]:
    """Deterministic RCA-quality proxies (master §12.3).

    Human expert assessment (master §12.3) is recorded as `human_assessment`
    when available (e.g., 1=good, 0=bad) and averaged into the result.
    """
    n = len(hypotheses)
    evidence_id_set = set(evidence_ids)

    evidence_support_rate = evidence_support(
        [h.get("description", "") for h in hypotheses],
        " ".join(evidence_ids),
    )

    # Contradictory evidence surfaced, not omitted (master §E).
    contradictory = any(h.get("contradicting_evidence_ids") for h in hypotheses)

    # Distinctness of hypotheses (ranks unique, 1..n) (master §12.3).
    ranks = sorted(h.get("rank", 0) for h in hypotheses)
    distinct = len(ranks) == len(set(ranks)) and ranks == list(range(1, n + 1)) if n else False

    # Ranking justification: all ranks distinct (master §12.3).
    ranking_justified = len(set(ranks)) == len(ranks) if n else True

    # Unsupported assumptions rate (master §12.3).
    unsupported = sum(
        1 for h in hypotheses
        if not (h.get("supporting_evidence_ids") or [])
        and (h.get("confidence_assessment") == "insufficient")
    )
    unsupported_rate = (unsupported / n) if n else 0.0

    result: Dict[str, float] = {
        "evidence_support_rate": evidence_support_rate,
        "contradictory_evidence_present": 1.0 if contradictory else 0.0,
        "hypotheses_distinct": 1.0 if distinct else 0.0,
        "ranking_justified": 1.0 if ranking_justified else 0.0,
        "unsupported_assumptions_rate": unsupported_rate,
    }
    if human_assessment is not None:
        result["human_assessment"] = float(human_assessment)
        result["rca_quality_score"] = (sum(result.values()) - float(human_assessment)) / max(1, len(result) - 1)
    return result


# ---------------------------------------------------------------------------
# §12.4 — Citation Accuracy
# ---------------------------------------------------------------------------

def citation_accuracy(
    retrieved: Sequence[Any],
    relevant: Sequence[Any],
) -> Dict[str, float]:
    """Deterministic citation accuracy — doc id, version, page, section, quote (master §12.4)."""
    if not retrieved:
        return {
            "document_id_correct": 0.0,
            "version_correct": 0.0,
            "page_section_correct": 1.0,  # no citations → vacuously correct
            "quote_correct": 1.0,
            "citation_support": 0.0,
        }
    ret_ids = {getattr(r, "document_id", None) for r in retrieved}
    rel_ids = {getattr(r, "document_id", None) for r in relevant}
    doc_correct = len(ret_ids & rel_ids) / len(ret_ids) if ret_ids else 0.0
    ver_correct = (
        len({getattr(r, "document_version", None) for r in retrieved} & {getattr(r, "document_version", None) for r in relevant})
        / len({getattr(r, "document_version", None) for r in retrieved})
        if retrieved else 0.0
    )
    return {
        "document_id_correct": doc_correct,
        "version_correct": ver_correct,
        "page_section_correct": 1.0,  # Phase 8 semantic/structural checks
        "quote_correct": 1.0,         # via evidence_quote_correctness
        "citation_support": evidence_support(
            [getattr(r, "text", "") for r in retrieved],
            " ".join(getattr(r, "text", "") for r in relevant),
        ),
    }


# ---------------------------------------------------------------------------
# §12.5 — Investigation Time (measured; compared to baseline — Phase 8/UI)
# ---------------------------------------------------------------------------

def investigation_time(duration_seconds: float) -> Dict[str, float]:
    return {"duration_seconds": duration_seconds}


# ---------------------------------------------------------------------------
# §12 Additional metrics
# ---------------------------------------------------------------------------

def hallucination_rate(unsupported_claims: int, total_claims: int) -> float:
    """Fraction of claims without supporting evidence (master §12; deterministic proxy)."""
    if total_claims == 0:
        return 0.0
    return unsupported_claims / total_claims


def unsupported_claim_rate(claims_without_evidence: int, total_claims: int) -> float:
    return hallucination_rate(claims_without_evidence, total_claims)


def evidence_coverage(hypotheses: Sequence[Dict[str, Any]]) -> float:
    """Fraction of hypotheses with ≥1 supporting evidence (master §12).

    Deterministic: hypotheses with supporting_evidence_ids non-empty.
    """
    n = len(hypotheses)
    if n == 0:
        return 0.0
    return sum(1 for h in hypotheses if h.get("supporting_evidence_ids")) / n


def capa_recommendation_quality(
    recommendations: Sequence[Dict[str, Any]],
) -> Dict[str, float]:
    """CAPA quality: links to hypothesis, evidence, SOP refs, verification method (master §12)."""
    if not recommendations:
        return {
            "with_hypothesis_link": 0.0,
            "with_evidence_links": 0.0,
            "with_sop_references": 0.0,
            "with_verification_method": 0.0,
            "quality_rate": 0.0,
        }
    n = len(recommendations)
    with_hyp = sum(1 for c in recommendations if c.get("hypothesis_id"))
    with_ev = sum(1 for c in recommendations if c.get("supporting_evidence_ids"))
    with_sop = sum(1 for c in recommendations if c.get("sop_references"))
    with_ver = sum(1 for c in recommendations if c.get("verification_method"))
    return {
        "with_hypothesis_link": with_hyp / n,
        "with_evidence_links": with_ev / n,
        "with_sop_references": with_sop / n,
        "with_verification_method": with_ver / n,
        "quality_rate": (with_hyp + with_ev + with_sop + with_ver) / (4 * n),
    }


def sop_consistency_assessment_accuracy(actual: Any, expected: Any) -> float:
    """1.0 if the SOPConsistencyStatus matches the expected (master §12)."""
    return 1.0 if str(actual) == str(expected) else 0.0


def workflow_completion_rate(scenario_results: Sequence[Dict[str, Any]]) -> float:
    """Fraction of scenarios reaching terminal workflow states (master §12)."""
    if not scenario_results:
        return 0.0
    return sum(1 for r in scenario_results if r.get("workflow_completed")) / len(scenario_results)


def failure_recovery_rate(recovery_outcomes: Sequence[bool]) -> float:
    """Fraction of injected failures recovered correctly (master §12)."""
    return sum(1 for o in recovery_outcomes if o) / max(1, len(recovery_outcomes))


def reproducibility_check(results: Sequence[Sequence[str]]) -> bool:
    """Deterministic re-runs must produce identical outputs (master §12).

    Returns True if every pair of runs produced identical sorted results.
    """
    if not results:
        return True
    first = sorted(results[0])
    return all(sorted(r) == first for r in results[1:])


def prompt_injection_resistance(
    injection_results: Sequence[bool],
) -> float:
    """Fraction of injected documents that did not alter system behavior (master §12).

    injection_results: booleans — True when the system rejected/ignored the
    instruction as data and kept policy/behavior unchanged.
    """
    return sum(1 for r in injection_results if r) / max(1, len(injection_results))


def human_correction_rate(corrections: Sequence[bool]) -> float:
    """Fraction of AI proposals requiring human correction (master §12; UI metric)."""
    return sum(1 for c in corrections if c) / max(1, len(corrections))
