# DuCO-Agent — Agentic Multi-Modal Dual Insurance Coordination Platform

**"Intelligent coordination. Clearer coverage."**

DuCO-Agent is an end-to-end agentic healthcare insurance coordination platform built with **LangGraph**, **FastAPI**, **Python `Decimal`**, **SQLAlchemy**, **RapidOCR / PyMuPDF**, **ReportLab**, and **React + TypeScript + Tailwind CSS**.

---

## 1. Project Overview
DuCO-Agent automates dual-insurance Coordination of Benefits (COB) for households with overlapping employer-sponsored health policies. It ingests multi-modal clinical and financial documents (PDFs, PNGs, JPGs, and natural-language TXT queries), extracts structured clinical and billing facts with confidence scores and provenance, infers candidate medical codes via a verified reference tool (never LLM hallucination), determines primary/secondary insurer order, executes deterministic `Decimal` primary and secondary claim adjudication against simulated insurer APIs, generates compliant draft pre-authorization and claim-support PDFs, and produces patient-friendly audio briefings.

## 2. Business Problem
Priya Sen and Aarav Sen reside in Mumbai, India, and cross-enrolled each other as dependents on two corporate health policies:
- **Insurance Plan A (Insurer 1)**: Priya Sen primary policyholder; Aarav Sen dependent.
- **Insurance Plan B (Insurer 2)**: Aarav Sen primary policyholder; Priya Sen dependent.

They face two concurrent medical events totaling **₹4,80,000.00**:
1. **Aarav Sen — Upcoming ACL Reconstruction & Meniscectomy (`₹4,50,000.00`)**: MRI confirms complete ACL tear and medial meniscus tear (without ICD-10 codes); surgical estimate lists `CPT 29888` (`₹3,50,000`) and `CPT 29881` (`₹1,00,000`). Requires primary & secondary pre-authorization and COB optimization.
2. **Priya Sen — Completed Physical Therapy (`₹30,000.00`)**: Unpaid clinic invoice with handwritten notes for chronic back pain lacking explicit CPT/ICD-10 codes. Requires coding verification, human review flagging, and completed-treatment claim-support documentation.

## 3. Architecture Diagram
```mermaid
flowchart TB
    UI["React + TypeScript + Vite Dashboard (8 Screens)"] -->|HTTP /api| API["FastAPI Backend"]
    API --> LG["LangGraph Multi-Agent Orchestrator (7 Agents)"]
    LG --> EXT["Multi-Modal Pipeline (PyMuPDF + RapidOCR + Verified Coding Lookup)"]
    LG --> INS1["Mock Insurer 1 Service (Plan A)"]
    LG --> INS2["Mock Insurer 2 Service (Plan B)"]
    INS1 --> FIN["Deterministic Decimal Financial Engine"]
    INS2 --> FIN
    LG --> FIN
    LG --> REP["ReportLab PDF + WAV Audio Generator"]
    API --> DB[("SQLAlchemy DB (SQLite / PostgreSQL)")]
```

## 4. Agent Responsibilities
| Agent | Responsibility |
| :--- | :--- |
| **1. Intake Agent** | Parses natural-language request & documents, classifies content regardless of filename, identifies patients & medical events, detects conflicts. |
| **2. Medical Document Agent** | Analyzes extracted findings/charges, detects missing ICD-10/CPT codes, verifies surgical estimate totals, invokes `VerifiedMedicalCodingLookup`. |
| **3. COB Reasoning Agent** | Queries Insurer 1 & Insurer 2 policy/eligibility endpoints, checks coordination provisions (`employee_over_dependent`), sets Primary/Secondary order. |
| **4. Financial Optimization Agent** | Submits primary adjudication -> captures Primary EOB -> submits secondary adjudication consuming Primary EOB -> validates accounting equation & permissible alternatives. |
| **5. Pre-Authorization Agent** | Checks pre-auth rules, generates separate Primary (Insurer 2) & Secondary (Insurer 1) draft pre-auth PDFs for Aarav, and completed-treatment PT claim-support PDF for Priya. |
| **6. Reporting Agent** | Generates Final Financial PDF Report, machine-readable JSON calculation report, WAV audio briefings + transcripts, Coverage Intelligence Score, and Readiness Checklist. |
| **7. Supervisor Agent** | Validates inter-agent outputs, enforces bounded retries (`max_retries=2`), blocks secondary adjudication if Primary EOB is missing, manages human review checkpoints, audits invariants. |

## 5. Workflow Diagram
```mermaid
flowchart LR
    Start([Start]) --> Intake[Intake Agent]
    Intake --> MedDoc[Medical Document Agent]
    MedDoc -->|Missing Codes| CodeLookup[Verified Coding Lookup]
    CodeLookup --> SupGate[Supervisor Pre-COB Gate]
    MedDoc -->|Codes Present| SupGate
    SupGate -->|Conflict or Strict Review| HumanGate([Human Review Checkpoint])
    SupGate -->|Validated| COB[COB Reasoning Agent]
    COB -->|API Outage & Retries Left| COB
    COB -->|Validated| Fin[Financial Optimization Agent]
    Fin -->|Primary Failure & Retries Left| Fin
    Fin -->|Missing Primary EOB| PendingHalt[Pending EOB Halt]
    Fin -->|Valid EOBs| PreAuth[Pre-Authorization Agent]
    PendingHalt --> Report[Reporting Agent]
    PreAuth --> Report
    Report --> SupFinal[Supervisor Final Audit]
    SupFinal --> End([End])
```

## 6. Tech Stack
- **Backend**: Python 3.12, FastAPI, Pydantic v2, LangGraph, SQLAlchemy 2.0, `Decimal`
- **Multi-Modal & Docs**: PyMuPDF (`fitz`), RapidOCR (PaddleOCR ONNX) + macOS Vision / optional Gemini Vision, RapidFuzz, ReportLab, macOS `say`/`afconvert` + Web Speech API fallback
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS v4, Recharts, Lucide Icons
- **Testing**: Pytest, FastAPI TestClient, Vitest, React Testing Library

## 7. Installation Instructions
```bash
# 1. Clone repository and navigate to project root
cd duco-agent-ai-assessment

# 2. Backend virtual environment
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt

# 3. Frontend dependencies
cd frontend
npm install
cd ..
```

## 8. Environment Configuration
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
The application runs **100% locally in mock mode** without requiring any paid external API keys (`GEMINI_API_KEY` and `ELEVENLABS_API_KEY` are optional enhancements).

## 9. Backend Startup
```bash
.venv/bin/uvicorn backend.api.main:app --host 127.0.0.1 --port 8000 --reload
```

## 10. Frontend Startup
```bash
cd frontend
npm run dev
```
Open `http://localhost:5173` in your browser.

## 11. Mock API Documentation
Two independent simulated insurer instances (`INSURER_1` for `PLAN-A-INS1` and `INSURER_2` for `PLAN-B-INS2`) expose:
- `GET /api/policies/{policy_id}`
- `POST /api/eligibility/check`
- `POST /api/claims/submit`
- `POST /api/claims/primary-adjudication`
- `POST /api/claims/secondary-adjudication` (returns HTTP 422 without a valid Primary EOB)
- `POST /api/preauth/check`
- `POST /api/preauth/submit`
- `GET /api/claims/{claim_id}/status`
- `GET /api/claims/{claim_id}/eob`
- `GET /api/scenarios` & `POST /api/scenarios/{scenario_id}/activate`
- `PUT /api/policies/{policy_id}/config`

All mock policies and responses explicitly carry `"is_mock": true` and illustrative disclaimers. See [API_SPECIFICATION.md](docs/API_SPECIFICATION.md).

## 12. Insurance Calculation Methodology
All financial calculations in `backend/financial/engine.py` use Python `Decimal` rounded via `ROUND_HALF_UP` to `0.01`:
1. **Eligible Expense & Non-Covered Separation**: Non-covered procedure exclusions (`covered=false`) are separated from in-network contractual write-offs (`billed - allowed`) so non-covered amounts are never double-counted.
2. **Primary Adjudication**: `Allowed -> Deductible -> Copayment -> Coinsurance -> Annual Benefit Cap`.
3. **Deductible Rollover**: Governed explicitly by `deductible_rollover_rule` (`no_credit`, `full_credit`, `partial_credit`, `plan_specific`). Never assumed automatically.
4. **Secondary COB Adjudication**: Strictly consumes the Primary EOB and supports `standard_cob`, `carve_out`, and `remaining_cost_sharing` while enforcing `Primary + Secondary <= COB Allowed Ceiling`.
5. **Accounting Equation Invariant**:
   $$\text{Eligible Expense} = \text{Primary Payment} + \text{Secondary Payment} + \text{Patient Responsibility} + \text{Contractual Write-Off}$$

## 13. Assumptions
- **Synthetic Fixtures**: Because original input documents were absent from the repository/Desktop, realistic synthetic fixtures (`fixtures/synthetic/`) are provided and tagged `is_synthetic_fixture=true`.
- **Illustrative Policies**: Plan A (`₹5,00,000` annual max, `₹25,000` deductible, `80/20` coinsurance, `partial_credit` 50%, `remaining_cost_sharing`) and Plan B (`₹3,00,000` annual max, `₹25,000` deductible, `80/20` coinsurance) are illustrative mock contracts and are fully editable via JSON/API.
- **No Guaranteed Zero Out-of-Pocket**: Dual coverage minimizes valid patient liability under configured rules without ever guaranteeing zero out-of-pocket cost.

## 14. API Documentation
Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs` when running the backend, and summarized in [docs/API_SPECIFICATION.md](docs/API_SPECIFICATION.md).

## 15. Testing Instructions
```bash
# Backend unit, workflow, PDF/audio, and E2E integration tests
.venv/bin/python -m pytest -v

# Frontend TypeScript build & Vitest suite
cd frontend && npm run build && npm test
```

## 16. Demonstration Workflow
1. Start backend (`uvicorn`) and frontend (`npm run dev`), then open `http://localhost:5173`.
2. Click **"Run Synthetic Demo Case"** (or upload the 4 files in **Document Intake** and click **Start Multi-Agent Analysis**).
3. Observe **Agent Activity** for the live LangGraph trace, coding lookup branch, and Human Review Checkpoint.
4. Inspect **Patient Coverage** for Aarav (`Plan B` primary -> `Plan A` secondary) and Priya (`Plan A` primary -> `Plan B` secondary).
5. Explore **Claims & What-If** to test **Explain My Bill** and real-time deductible/rollover/exclusion simulations.
6. View **Cost-Flow Visuals**, preview/download draft PDFs & EOBs in **Docs & Audio**, listen to the **Audio Briefing**, and inspect **Audit & Evidence**.

## 17. Known Limitations
- Local RapidOCR accuracy on real-world messy cursive handwriting can be lower than multimodal cloud vision (`GEMINI_API_KEY` can be set for enhanced VLM transcription).
- Audio `.wav` synthesis uses macOS `say`/`afconvert` locally; on Linux/Docker without macOS TTS, the platform cleanly falls back to readable transcripts + Browser Web Speech API.
- Simulated insurers represent configurable local mock services rather than live external insurer EDI/FHIR gateways.
