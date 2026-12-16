# PharmaGuard AI
### Evidence-Grounded GMP Deviation Investigation & CAPA Decision-Support Platform

**Turning pharmaceutical investigation documents into traceable evidence, structured reasoning, and human-governed quality decisions.**

PharmaGuard AI is an evidence-grounded investigation platform designed to assist pharmaceutical Quality teams in investigating GMP deviations. It combines document intelligence, hybrid retrieval, knowledge graphs, multi-agent analysis, evidence verification, conflict detection, and auditable human review into a unified investigation workflow.

Instead of treating an LLM response as an answer, PharmaGuard focuses on a more important engineering problem:

**Can every investigation claim be traced to evidence, challenged when contradictory information exists, and reviewed by an authorized human before it becomes a decision?**

The platform is designed around evidence provenance, deterministic-first execution, permission enforcement, and explicit separation between AI-generated proposals and human-approved decisions.

> **Project status:** Conditionally Ready for Controlled Evaluation · Product Scope Frozen  
> **Release scope:** Local / single-site Windows deployment  
> **Version:** 0.1.0

---

## The Problem

Pharmaceutical deviation investigations frequently involve fragmented documents, historical records, measurement data, SOP references, and multiple sources of potentially conflicting evidence.

Investigators must connect these sources while preserving traceability and maintaining control over the final Quality decision.

Conventional AI assistants can generate convincing summaries, but convincing text is not necessarily verified evidence.

PharmaGuard addresses this challenge through five engineering principles:

- **Evidence before conclusions:** Investigation claims must be grounded in identifiable source evidence.
- **Traceability by design:** Evidence maintains its relationship with source documents and investigations.
- **Contradictions must remain visible:** Conflicting information must not disappear because an unrelated statement sounds like a resolution.
- **Uncertainty is an acceptable outcome:** The system can abstain rather than manufacture certainty.
- **Humans retain authority:** AI can analyze and propose, but authorized Quality personnel make governed decisions.

## What Makes PharmaGuard Different?

| Engineering capability | Implementation |
|---|---|
| Evidence provenance | Immutable document versions, SHA-256 hashes, source references, and evidence ownership |
| Hybrid retrieval | BM25, FAISS-based vector retrieval, and Reciprocal Rank Fusion |
| Knowledge representation | Typed knowledge graph using NetworkX |
| Investigation reasoning | Seven task-specific agents coordinated through a nine-stage workflow |
| Conflict detection | Contextual conflict identification and finding-specific resolution |
| Measurement analysis | Structural pairing with abstention when relationships are ambiguous |
| Evidence verification | Citation validation, provenance checks, and investigation-scoped ownership |
| Decision governance | RBAC, resource-level authorization, and human-only approval |
| Auditability | Hash-chained audit history and signed local checkpoints |
| Reporting | Canonical report generation with Markdown, PDF, and editable DOCX export |

## Core Capabilities

### 1. Document Intelligence

Ingest and process investigation documents through a structured pipeline.

- PDF, DOCX, CSV, and TXT ingestion.
- Document classification and extraction.
- Document chunking and indexing.
- Immutable document versioning.
- SHA-256 source integrity.
- Document library with search and filtering.
- SOP version management and human approval.

### 2. Evidence-Grounded Retrieval

Retrieve relevant information from source documents and historical investigation records.

- BM25 lexical retrieval.
- FAISS-based vector retrieval.
- Reciprocal Rank Fusion.
- Evidence-to-document provenance.
- Citation verification.
- Investigation-scoped evidence access.
- Explicit handling of missing or unsupported evidence.

Evidence is not considered trustworthy merely because an AI model generated it.

### 3. Nine-Stage Investigation Workflow

PharmaGuard coordinates investigation activities through a structured workflow:

1. **Document Analysis** — Understand and classify source materials.
2. **Hybrid Retrieval** — Retrieve relevant evidence and historical records.
3. **Historical Analysis** — Identify relevant previous investigation patterns.
4. **Timeline Reconstruction** — Organize events and measurement records.
5. **Root Cause Analysis** — Generate candidate explanations.
6. **Evidence Verification** — Examine supporting and contradictory evidence.
7. **CAPA Recommendation** — Propose corrective and preventive actions.
8. **SOP Consistency** — Examine relevant procedural references.
9. **Investigation Reporting** — Produce a traceable investigation report.

The workflow is deterministic-first. External LLM assistance is optional and does not replace verification or authorization controls.

### 4. Evidence Sufficiency and Conflict Handling

PharmaGuard uses three explicit investigation outcomes:

| Status | Meaning |
|---|---|
| `SUFFICIENT_EVIDENCE` | Available evidence satisfies the configured sufficiency criteria |
| `INSUFFICIENT_EVIDENCE` | Evidence is incomplete, ambiguous, or unresolved |
| `NO_DEVIATION_DETECTED` | The evaluated evidence does not establish a deviation within the supported assessment scope |

The system preserves the distinction between missing evidence, contradictory evidence, and evidence that supports a conclusion.

Measurement pairing uses structural relationships where available. Ambiguous unstructured relationships can result in abstention instead of speculative association.

### 5. Human-Controlled Quality Governance

AI is not the approval authority.

The governance layer provides:

- Role-Based Access Control (RBAC).
- Least-privilege permissions.
- Investigation-level resource ownership.
- Evidence ownership enforcement.
- Controlled investigation state transitions.
- Idempotent approval handling.
- Human review and approval.
- Auditable decision history.

AI and system-level approval attempts are rejected. Authorized human reviewers retain control over governed Quality decisions.

### 6. Auditable Reporting

Generate investigation reports from canonical, persisted report data.

Supported formats:

- Markdown.
- PDF.
- DOCX.

Reports distinguish AI-generated proposals, source-backed evidence, unresolved conflicts, and human-approved decisions.

PDF and DOCX export includes source references and report integrity information. Export authorization is enforced at the investigation level.

---

## Architecture

```text
                     PHARMAGUARD AI
                            |
                    React 19 Frontend
                       /app
                            |
                     Typed API Client
                            |
                       FastAPI
                            |
                   Policy & RBAC Engine
                            |
                 Investigation Orchestrator
                       State Machine
                            |
                 Nine-Stage Workflow
                            |
        +-------------------+-------------------+
        |                   |                   |
   Document             Retrieval          Knowledge Graph
 Intelligence          Engine              NetworkX
        |                   |                   |
        +-------------------+-------------------+
                            |
                    Seven Task-Specific
                         Agents
                            |
                 Evidence Verification
                            |
              Sufficiency / Conflict / Coverage
                            |
                  Human Review Boundary
                            |
             +--------------+--------------+
             |                             |
         SQLite                     Filesystem
       SQLAlchemy                  Document Storage
             |
       Audit Hash Chain
             |
      Canonical ReportPackage
             |
       +-----+------+ 
       |            |
    Markdown       PDF
                    |
                  DOCX
```

### Technology Stack

| Layer | Technologies |
|---|---|
| Backend | Python 3.14, FastAPI |
| Data validation | Pydantic v2 |
| ORM and persistence | SQLAlchemy, SQLite |
| Frontend | React 19, TypeScript |
| Frontend tooling | Vite 8, Tailwind CSS 4 |
| Client state/data | React Router, TanStack Query |
| Retrieval | BM25, FAISS, Reciprocal Rank Fusion |
| Knowledge graph | NetworkX |
| Document processing | PyMuPDF and document loaders |
| Reporting | PyMuPDF, python-docx |
| Testing | pytest, Vitest, Playwright |
| Governance | RBAC, policy enforcement, audit hash chain |

## Engineering and Verification

PharmaGuard has undergone several rounds of adversarial testing and regression-based remediation.

Rather than treating a passing test suite as proof of correctness, the project includes regression tests for defects discovered during independent adversarial examination.

Examples of addressed issues:

- Context-insensitive conflict resolution.
- Cross-investigation evidence references.
- Incorrect suppression of single-source measurement discrepancies.
- Entity and numerical substring matching bypasses.
- Evidence ownership gaps in timeline and CAPA references.
- Document associations that were acknowledged by the API but not persisted.

### Latest Reported Verification Results

| Test / evaluation | Result |
|---|---:|
| Python regression | **416 passed, 0 failed, 0 skipped** |
| PDF/DOCX export regression | **6 passed** |
| React Vitest | **5 passed** |
| TypeScript typecheck | **0 errors** |
| ESLint | **0 errors, 15 warnings** |
| Production frontend build | **PASS** |
| Playwright browser tests | **11 passed + 4 Pilot login tests** |
| API investigation E2E | **27 investigations / 243 workflow stages returned HTTP 200** |
| Backup and restore | **PASS on isolated database** |

### External-Source Retrieval Evaluation

A scoped evaluation corpus contains seven official public sources, including FDA, eCFR, MHRA, EudraLex, and ICH materials.

Reported evaluation results:

- 7/7 sources ranked first.
- MRR: 1.0.
- 0 fabricated measurements in the evaluated scenarios.

These results describe the specific evaluation corpus and are not a general accuracy guarantee.

### Important Testing Qualification

The 416-test regression used a deliberately unavailable external LLM endpoint to verify deterministic pipeline behavior.

Consequently, these results do not establish live LLM provider availability or model-quality performance.

The reported browser suite also does not include a completed Playwright E2E test specifically for the PDF/DOCX download buttons.

---

## AI Model Configuration

PharmaGuard supports an optional model-configuration layer through `.env.example`.

The configuration template provides a central location for model-related settings:

```env
PHARMAGUARD_LLM_PROVIDER=
PHARMAGUARD_LLM_MODEL=
PHARMAGUARD_OPENAI_COMPATIBLE_BASE_URL=
PHARMAGUARD_OPENAI_API_KEY=
```

Potential endpoint configurations may include Gemini, OpenRouter, or other OpenAI-compatible services, subject to implementation and adapter availability.

**Important:** Provider examples are configuration references, not a claim that every provider has been fully integrated and validated. The operational status of each provider must be checked against the actual provider adapter.

The LLM is optional and operates in Shadow Mode. The deterministic investigation pipeline remains available without a live model provider.

Never commit real API keys or credentials. Use a local `.env` file based on `.env.example`.

## Security and Data Governance

The project incorporates several security and data-integrity controls:

- Local Pilot authentication with scrypt password hashing.
- Server-side authorization and role enforcement.
- Investigation-level resource ownership.
- Protected document and evidence access.
- Human-only governed approval.
- Hash-chained audit history.
- Local signed checkpoint functionality.
- Isolated Demo and Pilot storage.
- Backup and restore procedures.

These controls operate within the currently supported local deployment and trust boundaries.

## Project Status and Limitations

**Current release classification: Conditionally Ready for Controlled Evaluation.**

The product scope is frozen for the declared local/single-site evaluation scope.

Known limitations:

| Area | Current status |
|---|---|
| Deployment | Local / single-site Windows with SQLite and filesystem |
| Multi-workstation deployment | Not established |
| Cloud deployment | Not established |
| External OIDC identity provider | Not configured |
| AWS KMS/S3 external checkpoint | Not configured |
| Human usability evaluation | Not performed |
| Independent human validation | Not performed |
| Browser PDF/DOCX download E2E | Not performed |
| Live LLM model-quality evaluation | Not established |
| Unstructured measurement pairing | May abstain when ambiguous |
| External audit immutability | Not established beyond the local trust boundary |

PharmaGuard AI is a decision-support and investigation-assistance system.

**It is not currently GMP-compliant, regulatory-validated, independently validated, or approved for regulated production use.**

Deployment in a regulated environment requires an appropriate organizational assessment and validation process based on the intended use and applicable requirements.

---

## Quick Start

### Requirements

- Windows 10/11.
- Python 3.14.
- Node.js and npm.
- Git.

### 1. Clone the repository

```powershell
git clone https://github.com/Hkd225/PharmaGuard.git
cd PharmaGuard
```

### 2. Create the Python environment

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
python -m pip install -e .
```

### 3. Configure local environment

```powershell
Copy-Item .env.example .env
```

Edit `.env` only when local configuration is required.

Do not place real credentials in source code or commit them to GitHub.

### 4. Install frontend dependencies

```powershell
cd frontend-web
npm ci
npm run build
cd ..
```

### 5. Start PharmaGuard Demo

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_pharmaguard_demo.ps1
```

Open:

```text
http://127.0.0.1:8000/app
```

The launcher and application configuration determine the actual available port. Ensure the configured port is not already occupied by another application.

Stop the Demo:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_pharmaguard_demo.ps1 -Stop
```

For additional configuration and troubleshooting, see the project documentation.

### 6. Run backend regression tests

```powershell
$env:PYTHONPATH = "src"
$env:PHARMAGUARD_LLM_BASE_URL = "http://127.0.0.1:1"

.\.venv\Scripts\python.exe -m pytest tests -q
```

The unavailable LLM endpoint is intentional in the deterministic regression configuration.

---

## Repository Structure

```text
PharmaGuard/
|
|-- src/
|   `-- pharmaguard/
|       |-- agents/
|       |-- api/
|       |-- domain/
|       |-- evaluation/
|       |-- governance/
|       |-- ingestion/
|       |-- knowledge_graph/
|       |-- orchestration/
|       |-- providers/
|       |-- reporting/
|       |-- retrieval/
|       |-- storage/
|       `-- verification/
|
|-- frontend-web/
|   |-- src/
|   |-- e2e/
|   |-- package.json
|   `-- vite.config.ts
|
|-- frontend/
|   `-- app.py                 # Legacy Streamlit frontend
|
|-- tests/
|   |-- unit/
|   |-- e2e/
|   |-- evaluation/
|   `-- regression/
|
|-- scripts/
|
|-- docs/
|   `-- final_completion/
|       |-- validation/
|       |-- reports/
|       |-- operations/
|       |-- human_evaluation/
|       `-- independent_validation/
|
|-- pharmaguard_prototype_freeze/
|-- pharmaguard_external_validation_corpus_v1/
|-- pharmaguard_export_artifacts/
|-- pharmaguard_external_checkpoint_infra/
|-- pharmaguard_synthetic_e2e/
|-- pharmaguard_grounding_eval_v1/
|
|-- .env.example
|-- .gitignore
|-- LICENSE
|-- pyproject.toml
`-- README.md
```

## Documentation

The full documentation package is available under [`docs/`](docs/).

Important references:

- [Product Completion Report](docs/final_completion/product_completion_report.md)
- [Final Release Decision](docs/final_completion/final_release_decision.md)
- [Validation Package Index](docs/final_completion/validation/validation_package_index.md)
- [Intended Use](docs/final_completion/validation/intended_use.md)
- [Requirements Traceability Matrix](docs/final_completion/validation/requirements_traceability_matrix.md)
- [Risk Assessment](docs/final_completion/validation/risk_assessment.md)
- [Export Validation Report](docs/final_completion/reports/export_validation_report.md)
- [Known Limitations](docs/final_completion/known_limitations.md)

## Project Philosophy

PharmaGuard is built around a simple principle:

> **An AI-generated explanation is not evidence. A plausible conclusion is not a verified conclusion. And an automated recommendation is not an authorized Quality decision.**

The goal is not to maximize autonomy at the expense of reliability.

The goal is to make complex investigations more traceable, explainable, reviewable, and operationally useful.

---

## License

This project is distributed under the [MIT License](LICENSE).

Third-party components and external source materials remain subject to their respective licenses and terms.

## Disclaimer

PharmaGuard AI is an engineering project for controlled evaluation and decision-support research. It does not replace a pharmaceutical Quality Management System, qualified personnel, approved procedures, or applicable regulatory validation.

It must not be used as an authority for batch release, manufacturing authorization, or final Quality decisions.

---

**Built with a focus on evidence integrity, AI engineering, and human-governed decision support.**
