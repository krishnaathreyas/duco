# API Specification

## Health & Scenarios
- `GET /api/health` — Backend readiness & mock mode status
- `GET /api/scenarios` — List all 6 configurable insurance test scenarios
- `POST /api/scenarios/{scenario_id}/activate` — Activate a scenario configuration

## Mock Insurer Endpoints (Insurer 1 & Insurer 2)
- `GET /api/policies` — List all configured mock policies
- `GET /api/policies/{policy_id}` — Fetch policy rules (`PLAN-A-INS1` or `PLAN-B-INS2`)
- `PUT /api/policies/{policy_id}/config` — Patch policy parameters or toggle simulated outage (`simulate_outage`)
- `POST /api/eligibility/check` — Check member enrollment, role, deductibles, and procedure coverage
- `POST /api/claims/submit` — Submit a claim to a mock insurer
- `POST /api/claims/primary-adjudication` — Adjudicate claim as primary insurer and emit Primary EOB
- `POST /api/claims/secondary-adjudication` — Adjudicate secondary COB claim (requires `primary_eob`; HTTP 422 if absent)
- `POST /api/preauth/check` — Check pre-authorization requirements & supporting checklist
- `POST /api/preauth/submit` — Submit draft pre-authorization packet
- `GET /api/claims/{claim_id}/status` — Retrieve claim status
- `GET /api/claims/{claim_id}/eob` — Retrieve persisted Primary/Secondary EOBs

## Case Orchestration, Review, Simulator & Delivery
- `GET /api/cases` — List persisted cases
- `POST /api/cases` — Create empty case
- `POST /api/cases/load-synthetic-demo` — Load 4 synthetic fixtures (and optionally analyze)
- `POST /api/cases/{case_id}/upload` — Multipart upload of PDF/PNG/JPG/TXT documents
- `POST /api/cases/{case_id}/analyze` — Execute LangGraph multi-agent workflow
- `GET /api/cases/{case_id}` — Fetch complete case state, traces, settlements, EOBs, docs, audio
- `PATCH /api/cases/{case_id}/documents/{document_id}/override` — Manual field correction + automatic re-run
- `POST /api/cases/{case_id}/human-review` — Submit `APPROVED`, `CORRECTED`, or `REJECTED` at checkpoint
- `POST /api/cases/{case_id}/what-if` — Real-time deterministic What-If financial simulator
- `GET /api/cases/{case_id}/documents/{doc_id}/download` — Download generated PDF/JSON report
- `GET /api/cases/{case_id}/documents/{doc_id}/preview` — Inline preview of generated PDF/JSON
- `GET /api/cases/{case_id}/audio/{scope}` — Stream WAV audio briefing (`aarav`, `priya`, `household`)
- `DELETE /api/cases/{case_id}` — Delete case and purge uploaded/generated files
