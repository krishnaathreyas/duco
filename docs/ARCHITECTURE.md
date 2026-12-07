# DuCO-Agent System Architecture

## Architectural Layers
1. **Presentation Layer (`frontend/`)**: React 18 + TypeScript + Tailwind CSS v4 SPA communicating with FastAPI over `/api`.
2. **API & Security Layer (`backend/api/`)**:
   - File upload validation (extension whitelist, max size 15 MB, SHA-256 hashing, path traversal prevention via `Path.resolve().is_relative_to()`).
   - Restricted CORS origins (`CORS_ORIGINS`).
   - Data retention deletion endpoint (`DELETE /api/cases/{case_id}`).
3. **Agentic Orchestration Layer (`backend/agents/`)**:
   - Compiled `langgraph.graph.StateGraph` with typed `WorkflowState`.
   - 7 specialized agents with conditional branches:
     - Missing codes -> `coding_lookup` (`VerifiedMedicalCodingLookup`)
     - Conflicts / strict review -> `human_review_checkpoint` (`AWAITING_HUMAN_REVIEW`)
     - Primary API outage / missing Primary EOB -> bounded retries -> `pending_eob_halt` (`PENDING_PRIMARY_EOB`)
4. **Multi-Modal Intelligence Layer (`backend/extraction/`)**:
   - PDFs: `PyMuPDF` text extraction with page-level OCR fallback for scanned PDFs.
   - Images: `Gemini Vision` (optional) -> `RapidOCR` (PaddleOCR ONNX) -> `macOS Vision` -> graceful fallback.
   - Content-based document classification resistant to misleading filenames.
5. **Mock Insurance Infrastructure (`backend/insurers/`)**:
   - Two independent `MockInsurerService` instances (`INSURER_1` / Plan A, `INSURER_2` / Plan B) backed by hot-configurable `policies.json` + 6 named scenarios.
6. **Deterministic Financial Engine (`backend/financial/`)**:
   - Pure `Decimal` arithmetic (`ROUND_HALF_UP`), 10 modular financial functions, COB limit enforcement, non-covered vs contractual write-off separation, and accounting equation verification.
7. **Persistence & Reporting (`backend/db/`, `backend/reports/`)**:
   - SQLAlchemy 2.0 ORM (11 relational tables) + ReportLab PDF generation + WAV/Web-Speech audio briefings.
