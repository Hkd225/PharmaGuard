# Human Usability Protocol

Status: protocol ready, **evaluation NOT PERFORMED** (no participants in this environment).
See `docs/human_usability_results.md`.

## Goal
Determine whether Quality users can complete investigation tasks without developer help, and find real confusion about evidence status, proposals vs approvals, and navigation.

## Participants
Target 3 formative participants first, then broaden:
- Investigator, QA Reviewer, QA Approver, Auditor/Quality administrator, Technical administrator.

Use a clean synthetic Pilot environment with demo accounts. Never use real patient, batch, or confidential data. Do not record personal data in artifacts.

## Tasks (without developer guidance)
1. Open the application and understand the environment.
2. Log in.
3. Create an investigation.
4. Upload an SOP.
5. Upload a deviation report.
6. Start analysis.
7. Find supporting evidence.
8. Understand a missing-evidence state.
9. Read the timeline.
10. Understand an RCA hypothesis.
11. Review proposed CAPA.
12. Open the draft report.
13. Submit for review.
14. Approve using the authorized QA identity.
15. Inspect audit history.
16. Close and reopen the application.
17. Resume the investigation.

## Measures
Task completion, completion time, user errors, requests for assistance, confusing terms, misinterpretation of statuses, ability to locate evidence, understanding of proposed vs approved, and overall feedback. Optional SUS questionnaire and facilitator notes.

## Procedure
Consent and briefing (the system is a prototype and cannot approve GMP decisions), think-aloud, neutral facilitation, debrief, then remediation of issues that cause misunderstanding of sufficiency, unverified evidence, proposal vs approval, navigation failure, lost work, accidental actions, or inability to resume.

After any remediation, rerun the regression suite.

## Reporting
Fill `docs/human_usability_results.md` only with actual participant results. A small sample is formative evidence, not statistical proof.
