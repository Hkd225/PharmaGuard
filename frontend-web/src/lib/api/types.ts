// Types mirror the FastAPI/Pydantic contracts in src/pharmaguard/domain/models.
// They are hand-written (documented mapping) rather than generated.

export interface AgentOutput {
  agent_id: string;
  output_type: string;
  status: "completed" | "failed" | "partial";
  data: Record<string, unknown>;
  data_hash: string;
  executed_at: number;
  error?: string | null;
  validator: string;
}

export interface Investigation {
  investigation_id: string;
  title: string;
  description: string;
  priority: number;
  status: string;
  deviation_id?: string | null;
  document_ids: string[];
  equipment_ids: string[];
  batch_ids: string[];
  active_agents: string[];
  agent_outputs: AgentOutput[];
  timeline_event_ids: string[];
  hypothesis_ids: string[];
  capa_ids: string[];
  verification_ids: string[];
  report_id?: string | null;
  review_requested_at?: number | null;
  review_action?: string | null;
  reviewed_by?: string | null;
  rejected_by?: string | null;
  closed_by?: string | null;
  owner_actor_id?: string | null;
  created_at: number;
  updated_at: number;
}

export interface TimelineEvent {
  event_id: string;
  investigation_id: string;
  event_type: string;
  description: string;
  event_time?: number | null;
  timezone?: string | null;
  source_ref?: string | null;
  evidence_ids: string[];
  entity?: string | null;
  parameter?: string | null;
  value?: number | null;
  unit?: string | null;
  is_conflicting: boolean;
  source_agent_id: string;
  created_at: number;
}

export interface Evidence {
  evidence_id: string;
  investigation_id: string;
  document_id: string;
  document_version: string;
  page_number?: number | null;
  section?: string | null;
  exact_quote: string;
  source_hash: string;
  timestamp?: number | null;
  extraction_method: string;
  verification_status: string;
  confidence?: string | null;
  support?: string | null;
  cited_by: string[];
  ingested_by: string;
  created_at: number;
}

export interface RootCauseHypothesis {
  hypothesis_id: string;
  investigation_id: string;
  rank: number;
  description: string;
  method: string;
  supporting_evidence_ids: string[];
  historical_incident_ids: string[];
  contradicting_evidence_ids: string[];
  assumptions: string[];
  confidence_assessment: string;
  missing_information: string[];
  status: string;
  reasoning_summary: string;
  source_agent_id: string;
  created_at: number;
}

export interface SOPReference {
  reference_id: string;
  sop_document_id: string;
  sop_version: string;
  clause_number?: string | null;
  section?: string | null;
  requirement_text: string;
  source_hash: string;
  evidence_ids: string[];
}

export interface CAPARecommendation {
  capa_id: string;
  investigation_id: string;
  hypothesis_id?: string | null;
  action_type: string;
  description: string;
  expected_outcome: string;
  risk_considerations: string;
  effectiveness_check: string;
  verification_method: string;
  responsible_role: string;
  approval_status: string;
  assumptions: string[];
  sop_references: SOPReference[];
  supporting_evidence_ids: string[];
  created_at: number;
}

export interface InvestigationReport {
  report_id: string;
  investigation_id: string;
  status: string;
  generated_by: string;
  version: number;
  content: string;
  content_hash: string;
  approved_by?: string | null;
  approved_at?: number | null;
  superseded_by?: string | null;
  generated_at: number;
}

export interface HumanReview {
  review_id: string;
  investigation_id: string;
  actor_id: string;
  role: string;
  action: string;
  timestamp: number;
  notes?: string | null;
}

export interface InvestigationArtifacts {
  investigation: Investigation;
  timeline_events: TimelineEvent[];
  hypotheses: RootCauseHypothesis[];
  capa_recommendations: CAPARecommendation[];
  reports: InvestigationReport[];
  reviews: HumanReview[];
  verification_results: unknown[];
}

export interface DocumentVersion {
  document_id: string;
  version: string;
  status: string;
  title: string;
  doc_type: string;
  source_path: string;
  storage_path: string;
  sha256: string;
  byte_size: number;
  page_count?: number | null;
  approved_by?: string | null;
  approved_at?: number | null;
  created_at: number;
  modified_at: number;
}

export interface DocumentSummary {
  document_id: string;
  name: string;
  title: string;
  doc_type: string;
  status: string;
  owner_role: string;
  version_count: number;
  approved_version?: string | null;
  created_at: number;
}

export interface PharmaDocument {
  document_id: string;
  name: string;
  title: string;
  doc_type: string;
  owner_role: string;
  tags: string[];
  versions: DocumentVersion[];
  status: string;
  created_at: number;
  updated_at: number;
}

export interface Meta {
  app: string;
  version: string;
  environment: string;
  mode: string;
  auth_mode?: string;
  llm_provider: string;
  llm_model: string;
  data_dir: string;
}

export interface ConflictFinding {
  entity: string;
  parameter: string;
  canonical_unit: string;
  event_time: number;
  values: number[];
  sources: string[];
  resolved: boolean;
  reason: string;
  material_unresolved: boolean;
}

export interface ConflictReport {
  investigation_id: string;
  finding_count: number;
  unresolved_count: number;
  findings: ConflictFinding[];
  note: string;
}

export interface AuditEventView {
  event_id: string;
  timestamp: number;
  actor_id: string;
  actor_role?: string | null;
  actor_type: string;
  action: string;
  entity_type: string;
  entity_id: string;
  event_type: string;
  previous_state?: string | null;
  new_state?: string | null;
  previous_hash?: string | null;
  event_hash?: string | null;
  details: Record<string, unknown>;
}

export interface AuditReport {
  investigation_id: string;
  chain_verified: boolean;
  chain_issues: string[];
  chain_length: number;
  count: number;
  events: AuditEventView[];
  note: string;
}

export interface ShadowItem {
  shadow_id: string;
  agent_name: string;
  output_type: string;
  model?: string | null;
  called: boolean;
  valid_json: boolean;
  pydantic_valid: boolean;
  fully_grounded: boolean;
  latency?: number | null;
  created_at: number;
  payload: Record<string, unknown>;
}

export interface ShadowReport {
  investigation_id: string;
  experimental: boolean;
  note: string;
  count: number;
  items: ShadowItem[];
}
