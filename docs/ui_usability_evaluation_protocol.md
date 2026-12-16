# UI Usability Evaluation Protocol

Status: **protocol only** · Participants: 0 · Results: see `ui_usability_results.md` (NOT PERFORMED).

Runtime rendering (AppTest) is not human usability validation.

## Objective
Assess whether Quality users can complete real investigation tasks in the PharmaGuard dashboard without confusion about evidence status, proposed-vs-approved state, or authority.

## Participant profiles (minimum 1 each)
| Role | Demo identity | Purpose |
|---|---|---|
| Investigator | qa-investigator@company.local | day-to-day case work |
| QA Reviewer | qa-reviewer@company.local | review correctness |
| QA Approver | qa-approver@company.local | approval authority |
| Auditor | qa-auditor@company.local | read-only oversight |
| Technical admin | it-admin@company.local | documents/environment |

All identities are synthetic demo identities; no real accounts.

## Tasks (15)
1. Create an investigation.
2. Upload a SOP.
3. Upload a deviation report.
4. Find relevant evidence.
5. Review the timeline.
6. Identify conflicting evidence.
7. Review RCA hypotheses.
8. Check CAPA recommendations.
9. Generate the report.
10. Submit for human review.
11. Approve as an authorized reviewer.
12. Inspect the audit record.
13. Identify an insufficient-evidence case.
14. Find the relevant SOP version.
15. Recover from an API error.

## Measures
- Task completion rate (completed / attempted).
- Time on task (start → success or abandonment).
- Error rate (wrong action, invalid state attempt).
- Navigation mistakes (wrong page selected first).
- Misunderstanding of evidence status (participant believes unverified = verified).
- Misunderstanding proposed vs approved.
- User-reported clarity (5-point Likert, neutral wording).
- Accessibility observations (keyboard-only, contrast, labels).

## Procedure
1. Consent + briefing: the system is a synthetic prototype and cannot approve GMP decisions.
2. Think-aloud per task; facilitator does not hint.
3. Record task outcome, time, and observed confusion.
4. Debrief with neutral questions ("Apa yang Anda pahami dari label ini?").
5. Do not record names or any personal data in artifacts.

## Rules
- No real company data, no production database.
- No frontend role escalation: use the documented demo identity selector only.
- Do not fabricate scores; leave the results document as NOT PERFORMED until real participants complete the session.
