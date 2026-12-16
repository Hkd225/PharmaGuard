"""Investigation API routes — master §7/§10.

Deterministic: RBAC via PolicyEngine (master §2.4); human-only approvals
(master §5/§6); every transition audited (master §5, §6, §9.4).
"""

from __future__ import annotations

import time
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from pharmaguard.agents import (
    CAPARecommendationAgent,
    DocumentAnalysisAgent,
    HistoricalInvestigationAgent,
    ReportGenerationAgent,
    RootCauseAnalysisAgent,
    SOPConsistencyAgent,
    TimelineReconstructionAgent,
)
from pharmaguard.agents.common import extract_keywords
from pharmaguard.agents.document_analysis import DocumentObservation
from pharmaguard.domain.contracts import AgentOutput
from pharmaguard.domain.enums import ActorType, InvestigationStatus, RoleName
from pharmaguard.domain.ids import new_id
from pharmaguard.domain.models import (
    AuditEvent,
    CAPARecommendation,
    HumanReview,
    Investigation,
    InvestigationReport,
    RootCauseHypothesis,
    TimelineEvent,
)
from pharmaguard.domain.settings import get_settings
from pharmaguard.governance import (
    APPROVE_INVESTIGATION,
    VIEW_AUDIT_LOG,
    CLOSE_INVESTIGATION,
    CREATE_INVESTIGATION,
    LIST_INVESTIGATIONS,
    READ,
    REJECT_INVESTIGATION,
    RUN_AGENTS,
    SUBMIT_FOR_REVIEW,
    TRANSITION_INVESTIGATION,
)
from pharmaguard.governance import PolicyEngine
from pharmaguard.orchestration import InvestigationWorkflow
from pharmaguard.orchestration.artifacts import (
    persist_capa_recommendations,
    persist_root_cause_hypotheses,
    persist_timeline_events,
)
from pharmaguard.storage.evidence_repository import EvidenceRepository
from pharmaguard.orchestration.lifecycle import TERMINAL_STATES
from pharmaguard.providers import build_llm_provider
from pharmaguard.storage.sqlite import (
    append_audit_event,
    document_exists,
    get_capa_recommendation,
    get_investigation,
    get_root_cause_hypothesis,
    list_audit_events,
    list_evidence,
    list_historical_incidents,
    list_investigations,
    list_llm_shadows,
    list_investigation_reports,
    list_human_reviews,
    list_pending_reviews,
    list_timeline_events,
    save_investigation,
    save_investigation_report,
    session_scope,
)

from .actor import ActorContext, get_current_actor
from .schemas import AssociateDocumentsRequest, CreateInvestigationRequest, InvestigationArtifacts

router = APIRouter(prefix="/investigments", tags=["investigments"])

POLICY = PolicyEngine()
WORKFLOW = InvestigationWorkflow()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _artifacts(session, investigation: Investigation) -> InvestigationArtifacts:
    hypotheses = [
        h for h in (
            get_root_cause_hypothesis(session, hid) for hid in investigation.hypothesis_ids
        ) if h
    ]
    recs = [
        r for r in (
            get_capa_recommendation(session, cid) for cid in investigation.capa_ids
        ) if r
    ]
    timeline = list_timeline_events(session, investigation_id=investigation.investigation_id)
    return InvestigationArtifacts(
        investigation=investigation,
        timeline_events=timeline,
        hypotheses=hypotheses,
        capa_recommendations=recs,
        reports=list_investigation_reports(session, investigation_id=investigation.investigation_id),
        reviews=list_human_reviews(session, investigation_id=investigation.investigation_id),
    )



def _require_resource(actor, inv):
    POLICY.require_resource_access(actor.role, actor.actor_id, inv.investigation_id, inv.owner_actor_id)

def _llm():
    """Opt-in LLM provider for agents (master §7; None → deterministic mode)."""
    return build_llm_provider(get_settings())


def _rca_decision(inv) -> dict:
    """Read the evidence-gate decision produced by the RCA stage."""
    defaults = {
        "evidence_sufficiency": "SUFFICIENT_EVIDENCE",
        "insufficient_evidence": False,
        "no_deviation_detected": False,
        "missing_information": [],
        "reasoning": "",
    }
    for out in reversed(inv.agent_outputs):
        if out.output_type == "root_cause_hypotheses" and out.status == "completed":
            data = out.data or {}
            return {
                "evidence_sufficiency": data.get("evidence_sufficiency", defaults["evidence_sufficiency"]),
                "insufficient_evidence": bool(data.get("insufficient_evidence", False)),
                "no_deviation_detected": bool(data.get("no_deviation_detected", False)),
                "missing_information": list(data.get("missing_information") or []),
                "reasoning": str(data.get("reasoning") or ""),
            }
    return defaults


def _idempotent(request: Request, operation: str, investigation_id: str, actor, session, action):
    """Execute `action` at most once per (operation, resource, actor, key).

    Same key + same request -> documented prior result.
    Same key + different request -> deterministic 409.
    Records commit in the SAME transaction as the state change and audit.
    """
    import json as _json

    from pharmaguard.domain.ids import sha256_of as _sha
    from pharmaguard.storage.sqlite import (
        get_idempotency_record,
        save_idempotency_record,
    )

    key = (request.headers.get("Idempotency-Key") or "").strip()
    if not key:
        return action()
    request_hash = _sha(f"{operation}|{investigation_id}|{actor.actor_id}")
    record_key = f"{operation}|{investigation_id}|{actor.actor_id}|{key}"
    existing = get_idempotency_record(session, record_key)
    if existing is not None:
        if existing.request_hash != request_hash:
            raise HTTPException(
                status_code=409, detail="Idempotency-Key reused with a different request")
        return _json.loads(existing.response)
    result = action()
    save_idempotency_record(
        session, record_key, operation, investigation_id, actor.actor_id,
        request_hash, _json.dumps(result.model_dump(mode="json")),
    )
    return result


def _run_stage(investigation_id, to_state, agent_factory, actor, reason):
    """Master §5/§6: validate → run agent → persist artifacts → transition → audit."""
    POLICY.require(actor.role, RUN_AGENTS)
    POLICY.require(actor.role, TRANSITION_INVESTIGATION, what=f"{investigation_id} → {to_state.value}")
    with session_scope() as session:
        inv = get_investigation(session, investigation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail=f"Investigation {investigation_id} not found")
        _require_resource(actor, inv)
        try:
            WORKFLOW.validate_transition(inv.status, to_state, reason)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        output: AgentOutput = agent_factory(inv, session)
        if output.status != "completed":
            # Fail closed: a failed/partial agent must NOT advance the workflow.
            raise HTTPException(
                status_code=500,
                detail=f"Stage failed ({output.status}): {output.error or 'no error detail'}",
            )
        WORKFLOW.save_agent_output(inv, output, session=session)
        _persist_stage_artifacts(session, inv, output)
        actor_type = ActorType.AGENT if actor.role == RoleName.SYSTEM else ActorType.HUMAN
        WORKFLOW.transition(
            inv,
            to_state,
            actor_id=actor.actor_id,
            reason=reason,
            actor_type=actor_type,
            session=session,
        )
        return inv


def _persist_stage_artifacts(session, investigation: Investigation, output: AgentOutput) -> None:
    """Master §D: persist typed artifacts produced by each stage."""
    if output.status != "completed":
        return
    if output.output_type == "timeline":
        events = [TimelineEvent(**e) for e in output.data.get("timeline_events", [])]
        persist_timeline_events(session, investigation, events)
    elif output.output_type == "root_cause_hypotheses":
        hyps = [RootCauseHypothesis(**h) for h in output.data.get("hypotheses", [])]
        persist_root_cause_hypotheses(session, investigation, hyps)
    elif output.output_type == "capa_proposals":
        recs = [CAPARecommendation(**c) for c in output.data.get("recommendations", [])]
        persist_capa_recommendations(session, investigation, recs)
    elif output.output_type == "report":
        if "report" in output.data:
            report = InvestigationReport(**output.data["report"])
            save_investigation_report(session, report)
            investigation.report_id = report.report_id
            save_investigation(session, investigation)
    # document_analysis / historical_comparison / sop_consistency — stored as
    # agent outputs (§D); Phase 8 adds evidence + verification storage.


# ---------------------------------------------------------------------------
# CRUD + workflow endpoints (master §7, §5, §6)
# ---------------------------------------------------------------------------

@router.post("", response_model=Investigation)
def create_investigation(
    request: CreateInvestigationRequest,
    actor: ActorContext = Depends(get_current_actor),
):
    POLICY.require(actor.role, CREATE_INVESTIGATION)
    with session_scope() as session:
        # Validate references before persisting (master §6).
        for doc_id in request.document_ids:
            if not document_exists(session, doc_id):
                raise HTTPException(status_code=404, detail=f"Document not found: {doc_id}")
        inv = Investigation(
            investigation_id=new_id("INV"),
            title=request.title,
            description=request.description,
            priority=request.priority,
            status=InvestigationStatus.CREATED,
            owner_actor_id=actor.actor_id,
            document_ids=request.document_ids,
            equipment_ids=request.equipment_ids,
            batch_ids=request.batch_ids,
        )
        save_investigation(session, inv)
        append_audit_event(
            session,
            AuditEvent(
                event_id=new_id("EVT"),
                actor_id=actor.actor_id,
                actor_type=ActorType.HUMAN,
                action="investigation_created",
                entity_type="investigation",
                entity_id=inv.investigation_id,
                event_type="created",
                details={"title": request.title, "priority": request.priority},
            ),
        )
        return inv


@router.get("", response_model=List[Investigation])
def list_investigations_endpoint(
    limit: int = Query(100, ge=1, le=500),
    status: Optional[str] = None,
    actor: ActorContext = Depends(get_current_actor),
):
    POLICY.require(actor.role, LIST_INVESTIGATIONS)
    try:
        st = InvestigationStatus(status) if status else None
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid status: {status}")
    with session_scope() as session:
        return list_investigations(session, status=st, limit=limit)


@router.get("/pending-reviews", response_model=List[Investigation])
def pending_reviews(actor: ActorContext = Depends(get_current_actor)):
    POLICY.require(actor.role, LIST_INVESTIGATIONS)
    with session_scope() as session:
        return list_pending_reviews(session)


@router.get("/incomplete", response_model=List[Investigation])
def incomplete(actor: ActorContext = Depends(get_current_actor)):
    """Investigations in non-terminal states (master §10: 'Incomplete')."""
    POLICY.require(actor.role, LIST_INVESTIGATIONS)
    with session_scope() as session:
        return [
            inv for inv in list_investigations(session, limit=500)
            if inv.status not in TERMINAL_STATES
        ]


@router.get("/{investigation_id}", response_model=Investigation)
def get_investigation_endpoint(investigation_id: str, actor: ActorContext = Depends(get_current_actor)):
    POLICY.require(actor.role, READ)
    with session_scope() as session:
        inv = get_investigation(session, investigation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        _require_resource(actor, inv)
        return inv


@router.get("/{investigation_id}/artifacts", response_model=InvestigationArtifacts)
def investigation_artifacts(investigation_id: str, actor: ActorContext = Depends(get_current_actor)):
    POLICY.require(actor.role, READ)
    with session_scope() as session:
        inv = get_investigation(session, investigation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        return _artifacts(session, inv)


@router.get("/{investigation_id}/reviews", response_model=List[HumanReview])
def investigation_reviews(investigation_id: str, actor: ActorContext = Depends(get_current_actor)):
    POLICY.require(actor.role, READ)
    with session_scope() as session:
        inv = get_investigation(session, investigation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        return list_human_reviews(session, investigation_id=investigation_id)


@router.post("/{investigation_id}/documents", response_model=Investigation)
def associate_documents(
    investigation_id: str,
    request: AssociateDocumentsRequest,
    actor: ActorContext = Depends(get_current_actor),
):
    POLICY.require(actor.role, TRANSITION_INVESTIGATION)
    with session_scope() as session:
        inv = get_investigation(session, investigation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        for doc_id in request.document_ids:
            if not document_exists(session, doc_id):
                raise HTTPException(status_code=404, detail=f"Document not found: {doc_id}")
        inv.document_ids = sorted(set(inv.document_ids) | set(request.document_ids))
        # PG-E2E-01: persist the association itself. The transition below only
        # writes status columns, so without this the documents were lost when
        # the investigation moved created -> document_collection.
        save_investigation(session, inv)
        if inv.status == InvestigationStatus.CREATED:
            # Master §5: association moves the investigation to DOCUMENT_COLLECTION.
            WORKFLOW.transition(
                inv, InvestigationStatus.DOCUMENT_COLLECTION,
                actor_id=actor.actor_id, reason="documents associated (master §5)",
                session=session,
            )
        append_audit_event(
            session,
            AuditEvent(
                event_id=new_id("EVT"),
                actor_id=actor.actor_id,
                actor_type=ActorType.HUMAN,
                action="documents_associated",
                entity_type="investigation",
                entity_id=inv.investigation_id,
                event_type="updated",
                details={"document_ids": request.document_ids},
            ),
        )
        return inv


# ---------------------------------------------------------------------------
# Stage endpoints (master §5; agents propose, humans approve)
# ---------------------------------------------------------------------------

@router.post("/{investigation_id}/run-analysis", response_model=Investigation)
def run_analysis_stage(investigation_id: str, actor: ActorContext = Depends(get_current_actor)):
    def _factory(inv, session):
        return DocumentAnalysisAgent(settings=get_settings(), llm=_llm()).run(
            {
                "investigation_id": inv.investigation_id,
                "document_ids": inv.document_ids,
                "query_terms": extract_keywords(f"{inv.title} {inv.description}")[:12],
            },
            session=session,
        )

    return _run_stage(
        investigation_id, InvestigationStatus.DOCUMENT_PROCESSING, _factory, actor,
        "document analysis complete",
    )


@router.post("/{investigation_id}/run-historical", response_model=Investigation)
def run_historical_stage(investigation_id: str, actor: ActorContext = Depends(get_current_actor)):
    def _factory(inv, session):
        return HistoricalInvestigationAgent(settings=get_settings(), llm=_llm()).run(
            {
                "investigation_id": inv.investigation_id,
                "query_terms": extract_keywords(inv.description)[:10],
            },
            session=session,
        )

    return _run_stage(
        investigation_id, InvestigationStatus.HISTORICAL_ANALYSIS, _factory, actor,
        "historical analysis complete",
    )


@router.post("/{investigation_id}/run-timeline", response_model=Investigation)
def run_timeline_stage(investigation_id: str, actor: ActorContext = Depends(get_current_actor)):
    def _factory(inv, session):
        return TimelineReconstructionAgent(settings=get_settings(), llm=_llm()).run(
            {
                "investigation_id": inv.investigation_id,
                "document_ids": inv.document_ids,
                "query_terms": extract_keywords(inv.description)[:10],
            },
            session=session,
        )

    return _run_stage(
        investigation_id, InvestigationStatus.TIMELINE_RECONSTRUCTION, _factory, actor,
        "timeline reconstruction complete",
    )


@router.post("/{investigation_id}/run-rca", response_model=Investigation)
def run_rca_stage(investigation_id: str, actor: ActorContext = Depends(get_current_actor)):
    def _factory(inv, session):
        observations = []
        for out in inv.agent_outputs:
            if out.output_type == "document_analysis" and out.status == "completed":
                observations = [DocumentObservation(**d) for d in out.data.get("observations", [])]
        return RootCauseAnalysisAgent(settings=get_settings(), llm=_llm()).run(
            {
                "investigation_id": inv.investigation_id,
                "timeline_events": list_timeline_events(session, investigation_id=inv.investigation_id),
                "historical_incidents": list_historical_incidents(session, investigation_id=inv.investigation_id),
                "document_observations": observations,
                "investigation_title": inv.title,
                "investigation_description": inv.description,
            },
            session=session,
        )

    return _run_stage(
        investigation_id, InvestigationStatus.ROOT_CAUSE_ANALYSIS, _factory, actor,
        "root cause analysis complete",
    )


@router.post("/{investigation_id}/run-capa", response_model=Investigation)
def run_capa_stage(investigation_id: str, actor: ActorContext = Depends(get_current_actor)):
    def _factory(inv, session):
        hyps = [get_root_cause_hypothesis(session, hid) for hid in inv.hypothesis_ids]
        return CAPARecommendationAgent(settings=get_settings(), llm=_llm()).run(
            {
                "investigation_id": inv.investigation_id,
                "hypotheses": [h for h in hyps if h],
                **_rca_decision(inv),
            },
            session=session,
        )

    return _run_stage(
        investigation_id, InvestigationStatus.CAPA_RECOMMENDATION, _factory, actor,
        "CAPA recommendation complete",
    )


@router.post("/{investigation_id}/run-sop-consistency", response_model=Investigation)
def run_sop_stage(investigation_id: str, actor: ActorContext = Depends(get_current_actor)):
    def _factory(inv, session):
        recs = [get_capa_recommendation(session, cid) for cid in inv.capa_ids]
        return SOPConsistencyAgent(settings=get_settings(), llm=_llm()).run(
            {"investigation_id": inv.investigation_id, "recommendations": [r for r in recs if r]},
            session=session,
        )

    return _run_stage(
        investigation_id, InvestigationStatus.SOP_CONSISTENCY_CHECK, _factory, actor,
        "SOP consistency check complete",
    )


@router.post("/{investigation_id}/run-report", response_model=Investigation)
def run_report_stage(investigation_id: str, actor: ActorContext = Depends(get_current_actor)):
    def _factory(inv, session):
        hyps = [get_root_cause_hypothesis(session, hid) for hid in inv.hypothesis_ids]
        recs = [get_capa_recommendation(session, cid) for cid in inv.capa_ids]
        return ReportGenerationAgent(settings=get_settings(), llm=_llm()).run(
            {
                "investigation_id": inv.investigation_id,
                "investigation_description": inv.description,
                "timeline_events": list_timeline_events(session, investigation_id=inv.investigation_id),
                "hypotheses": [h for h in hyps if h],
                "capa_recommendations": [r for r in recs if r],
                "verification_ids": inv.verification_ids,
                "unresolved_questions": [],
                **_rca_decision(inv),
            },
            session=session,
        )

    return _run_stage(
        investigation_id, InvestigationStatus.REPORT_GENERATION, _factory, actor,
        "report generation complete",
    )


# ---------------------------------------------------------------------------
# Human approval endpoints (master §2.5/§5/§6 — AI cannot approve/close)
# ---------------------------------------------------------------------------

@router.post("/{investigation_id}/submit-review", response_model=Investigation)
def submit_for_review(investigation_id: str, actor: ActorContext = Depends(get_current_actor)):
    POLICY.require(actor.role, SUBMIT_FOR_REVIEW)
    with session_scope() as session:
        inv = get_investigation(session, investigation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        try:
            WORKFLOW.transition(
                inv, InvestigationStatus.HUMAN_REVIEW,
                actor_id=actor.actor_id, reason="awaiting human review (master §5)",
                session=session,
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        inv.review_requested_at = int(time.time())
        save_investigation(session, inv)
        return inv


@router.post("/{investigation_id}/approve", response_model=Investigation)
def approve_investigation(investigation_id: str, request: Request, actor: ActorContext = Depends(get_current_actor)):
    POLICY.require(actor.role, APPROVE_INVESTIGATION)
    POLICY.assert_human_approval(actor.role, APPROVE_INVESTIGATION)
    with session_scope() as session:
        inv = get_investigation(session, investigation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        _require_resource(actor, inv)

        def _do():
            try:
                WORKFLOW.transition(
                    inv, InvestigationStatus.APPROVED,
                    actor_id=actor.actor_id, reason="human approval (master §5/§6)",
                    session=session,
                )
            except ValueError as exc:
                raise HTTPException(status_code=409, detail=str(exc))
            return inv

        return _idempotent(request, "approve_investigation", investigation_id, actor, session, _do)


@router.post("/{investigation_id}/reject", response_model=Investigation)
def reject_investigation(investigation_id: str, request: Request, actor: ActorContext = Depends(get_current_actor)):
    POLICY.require(actor.role, REJECT_INVESTIGATION)
    POLICY.assert_human_approval(actor.role, REJECT_INVESTIGATION)
    with session_scope() as session:
        inv = get_investigation(session, investigation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        _require_resource(actor, inv)

        def _do():
            try:
                WORKFLOW.transition(
                    inv, InvestigationStatus.REJECTED,
                    actor_id=actor.actor_id, reason="human rejection (master §5/§6)",
                    session=session,
                )
            except ValueError as exc:
                raise HTTPException(status_code=409, detail=str(exc))
            return inv

        return _idempotent(request, "reject_investigation", investigation_id, actor, session, _do)


@router.post("/{investigation_id}/close", response_model=Investigation)
def close_investigation(investigation_id: str, request: Request, actor: ActorContext = Depends(get_current_actor)):
    POLICY.require(actor.role, CLOSE_INVESTIGATION)
    POLICY.assert_human_approval(actor.role, CLOSE_INVESTIGATION)
    with session_scope() as session:
        inv = get_investigation(session, investigation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        _require_resource(actor, inv)

        def _do():
            try:
                WORKFLOW.transition(
                    inv, InvestigationStatus.CLOSED,
                    actor_id=actor.actor_id, reason="human close (master §5)",
                    session=session,
                )
            except ValueError as exc:
                raise HTTPException(status_code=409, detail=str(exc))
            return inv

        return _idempotent(request, "close_investigation", investigation_id, actor, session, _do)


# ---------------------------------------------------------------------------
# Retrieval + verification stages (master §3.2, §E; Phase 6 + 7)
# ---------------------------------------------------------------------------


@router.post("/{investigation_id}/run-retrieval", response_model=Investigation)
def run_retrieval_stage(investigation_id: str, actor: ActorContext = Depends(get_current_actor)):
    """Master §3.2/§5/§6: retrieve evidence from associated documents (deterministic)."""
    from pharmaguard.agents.common import extract_timestamps
    from pharmaguard.domain.enums import EvidenceStatus, ExtractionMethod
    from pharmaguard.domain.models import Evidence
    from pharmaguard.retrieval import HybridRetriever
    from pharmaguard.storage.sqlite import get_document, save_evidence

    def _factory(inv, session):
        settings = get_settings()
        retriever = HybridRetriever(settings)
        query = " ".join(extract_keywords(f"{inv.title} {inv.description}")[:12]) or "deviation"
        saved = []
        for doc_id in inv.document_ids:
            doc = get_document(session, doc_id)
            if doc is None:
                continue
            version = doc.approved_version or doc.current_version
            if version is None:
                continue
            results = retriever.retrieve(
                query, session,
                document_ids={doc_id},  # F1 — scope to the investigation (master §F1)
                document_versions={version.version},
                limit=settings.evidence_limit,
            )
            repo = EvidenceRepository(session)
            for r in results:
                evidence = repo.materialize(r, inv.investigation_id)
                evidence.extraction_method = ExtractionMethod.AGENT_EXTRACTION
                ts = extract_timestamps(r.text)
                evidence.timestamp = ts[0] if ts else None
                save_evidence(session, evidence)
                saved.append(evidence.evidence_id)
        return AgentOutput.from_agent(
            "retrieval_stage", "retrieval_evidence",
            {"evidence_ids": saved, "retrieved": len(saved)},
            validator="EvidenceList",
        )

    return _run_stage(
        investigation_id, InvestigationStatus.RETRIEVAL, _factory, actor,
        "evidence retrieval complete",
    )


@router.post("/{investigation_id}/run-verify", response_model=Investigation)
def run_verify_stage(investigation_id: str, actor: ActorContext = Depends(get_current_actor)):
    """Master §E (Phase 6): deterministic evidence verification (master §2.4)."""
    from pharmaguard.verification.engine import EvidenceVerificationEngine

    def _factory(inv, session):
        result = EvidenceVerificationEngine().verify_investigation(
            session, inv.investigation_id
        )
        return AgentOutput.from_agent(
            "verification_stage",
            "verification_result",
            {
                "verification_id": result.verification_id,
                "all_passed": result.all_passed,
                "checks": [c.model_dump() for c in result.checks],
            },
            validator="VerificationResult",
        )

    return _run_stage(
        investigation_id, InvestigationStatus.EVIDENCE_VERIFICATION, _factory, actor,
        "evidence verification complete",
    )


# ---------------------------------------------------------------------------
# Transparency views (material conflicts / audit trail / LLM shadow)
# ---------------------------------------------------------------------------


@router.get("/{investigation_id}/conflicts")
def investigation_conflicts(
    investigation_id: str, actor: ActorContext = Depends(get_current_actor)
):
    """Contextual material conflicts for an investigation (deterministic)."""
    from dataclasses import asdict

    from pharmaguard.agents.conflict import detect_conflicts, unresolved_conflicts

    POLICY.require(actor.role, READ)
    with session_scope() as session:
        inv = get_investigation(session, investigation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        _require_resource(actor, inv)
        timeline = list_timeline_events(session, investigation_id=investigation_id)
        quotes = [e.exact_quote for e in list_evidence(session, investigation_id, limit=2000)]
        findings = detect_conflicts(timeline, quotes)
        unresolved = unresolved_conflicts(findings)
        return {
            "investigation_id": investigation_id,
            "finding_count": len(findings),
            "unresolved_count": len(unresolved),
            "findings": [
                {**asdict(f), "material_unresolved": f in unresolved} for f in findings
            ],
            "note": (
                "A conflict is only material when independent sources disagree on "
                "the same entity/parameter/unit/timestamp and no verified resolution "
                "is present."
            ),
        }


@router.get("/{investigation_id}/audit")
def investigation_audit(
    investigation_id: str, actor: ActorContext = Depends(get_current_actor)
):
    """Read-only audit trail with hash-chain verification (VIEW_AUDIT_LOG)."""
    from pharmaguard.governance.audit_chain import verify_chain

    POLICY.require(actor.role, VIEW_AUDIT_LOG)
    with session_scope() as session:
        inv = get_investigation(session, investigation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        _require_resource(actor, inv)
        all_events = list_audit_events(session, limit=100000)
        chain_ok, issues = verify_chain([e.model_dump(mode="json") for e in all_events])
        mine = [e for e in all_events if e.entity_id == investigation_id]
        return {
            "investigation_id": investigation_id,
            "chain_verified": chain_ok,
            "chain_issues": issues[:20],
            "chain_length": len(all_events),
            "count": len(mine),
            "events": [
                {
                    "event_id": e.event_id,
                    "timestamp": e.timestamp,
                    "actor_id": e.actor_id,
                    "actor_role": e.actor_role,
                    "actor_type": e.actor_type.value,
                    "action": e.action,
                    "entity_type": e.entity_type,
                    "entity_id": e.entity_id,
                    "event_type": e.event_type,
                    "previous_state": e.previous_state,
                    "new_state": e.new_state,
                    "previous_hash": e.previous_hash,
                    "event_hash": e.event_hash,
                    "details": e.details,
                }
                for e in mine
            ],
            "note": (
                "Tamper-evident local hash chain. A database administrator able to "
                "rewrite the whole chain is not detected without an external signed "
                "checkpoint (not implemented)."
            ),
        }


@router.get("/{investigation_id}/llm-shadows")
def investigation_llm_shadows(
    investigation_id: str, actor: ActorContext = Depends(get_current_actor)
):
    """EXPERIMENTAL LLM shadow outputs (never official investigation results)."""
    import json as _json

    POLICY.require(actor.role, READ)
    with session_scope() as session:
        inv = get_investigation(session, investigation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        _require_resource(actor, inv)
        rows = list_llm_shadows(session, investigation_id=investigation_id)
        items = []
        for r in rows:
            try:
                payload = _json.loads(r.payload)
            except (TypeError, ValueError):
                payload = {"raw": r.payload}
            items.append({
                "shadow_id": r.shadow_id,
                "agent_name": r.agent_name,
                "output_type": r.output_type,
                "model": r.model,
                "called": bool(r.called),
                "valid_json": bool(r.valid_json),
                "pydantic_valid": bool(r.pydantic_valid),
                "fully_grounded": bool(r.fully_grounded),
                "latency": r.latency,
                "created_at": r.created_at,
                "payload": payload,
            })
        return {
            "investigation_id": investigation_id,
            "experimental": True,
            "note": (
                "EXPERIMENTAL Shadow Mode output. NOT an official investigation "
                "result; it never changes status, RCA, CAPA, approval or audit."
            ),
            "count": len(items),
            "items": items,
        }


# ---------------------------------------------------------------------------
# Report export (Gate B): PDF / DOCX from persisted canonical data
# ---------------------------------------------------------------------------

def _export(investigation_id: str, actor: ActorContext, fmt: str) -> Response:
    from pharmaguard.reporting.export import collect_report_package, render_docx, render_pdf

    POLICY.require(actor.role, READ)
    with session_scope() as session:
        inv = get_investigation(session, investigation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        _require_resource(actor, inv)
        if not inv.report_id:
            raise HTTPException(status_code=404, detail="Report not generated for this investigation")
        try:
            package = collect_report_package(session, investigation_id)
        except LookupError:
            raise HTTPException(status_code=404, detail="Investigation not found")
        if fmt == "pdf":
            payload, media, ext = render_pdf(package), "application/pdf", "pdf"
        else:
            payload = render_docx(package)
            media = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            ext = "docx"
    filename = f"pharmaguard-{investigation_id}.{ext}"
    return Response(
        content=payload,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{investigation_id}/report.pdf")
def export_report_pdf(investigation_id: str, actor: ActorContext = Depends(get_current_actor)):
    """Export the persisted investigation report as PDF (evidence-cited)."""
    return _export(investigation_id, actor, "pdf")


@router.get("/{investigation_id}/report.docx")
def export_report_docx(investigation_id: str, actor: ActorContext = Depends(get_current_actor)):
    """Export the persisted investigation report as editable DOCX."""
    return _export(investigation_id, actor, "docx")
