from __future__ import annotations

from decimal import Decimal
import json
from pathlib import Path
import shutil
from typing import Any, Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.agents.graph import build_duco_workflow
from backend.config.settings import BASE_DIR, get_settings
from backend.db.database import get_db
from backend.db.models import (
    AgentExecution,
    CaseRun,
    Claim,
    Document,
    EOBRecord,
    ExtractedData,
    FinancialCalculation,
    GeneratedDocument,
    HumanReviewAction,
    Patient,
)
from backend.extraction.pipeline import compute_sha256
from backend.financial.engine import run_coordinated_settlement, to_money
from backend.financial.models import PolicyFinancialProfile, ProcedureLineInput
from backend.insurers.service import get_insurance_registry

router = APIRouter(prefix="/api/cases", tags=["Cases & Orchestration"])

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".txt"}


def _safe_filename(original: str) -> str:
    base = Path(original).name
    cleaned = "".join(c for c in base if c.isalnum() or c in ("-", "_", "."))
    return cleaned or f"upload_{uuid.uuid4().hex[:8]}"


def _persist_workflow_outputs(
    db: Session,
    case: CaseRun,
    result: dict[str, Any],
) -> None:
    """Persist patients, extracted data, claims, EOBs, traces, financial calcs, and docs to SQLAlchemy."""
    # Clear previous derived records on re-run so state stays consistent
    db.query(Patient).filter(Patient.case_id == case.id).delete()
    db.query(Claim).filter(Claim.case_id == case.id).delete()
    db.query(AgentExecution).filter(AgentExecution.case_id == case.id).delete()
    db.query(FinancialCalculation).filter(FinancialCalculation.case_id == case.id).delete()
    db.query(GeneratedDocument).filter(GeneratedDocument.case_id == case.id).delete()
    db.flush()

    case.status = result.get("status", "COMPLETED")
    case.user_query = result.get("user_query", case.user_query)
    case.requires_human_review = bool(result.get("requires_human_review", False))
    case.workflow_state_json = {
        "cob_decisions": result.get("cob_decisions", {}),
        "eligibility_results": result.get("eligibility_results", {}),
        "preauth_records": result.get("preauth_records", []),
        "audio_briefings": result.get("audio_briefings", {}),
        "evidence_trail": result.get("evidence_trail", []),
        "conflicts_detected": result.get("conflicts_detected", []),
        "missing_info_flags": result.get("missing_info_flags", []),
        "pending_primary_eob": bool(result.get("pending_primary_eob", False)),
        "human_review_reasons": result.get("human_review_reasons", []),
    }
    case.coverage_score_json = result.get("coverage_score")
    case.readiness_checklist_json = result.get("readiness_checklist")

    # Update Documents + ExtractedData
    for ed in result.get("extracted_documents", []):
        doc_row = db.query(Document).filter(Document.id == ed["document_id"]).first()
        st = ed["structured"]
        if doc_row:
            doc_row.document_type = st.get("document_type")
            doc_row.patient_id = st.get("patient_id")
            doc_row.medical_event = st.get("medical_event")
            doc_row.classification_confidence = st.get("confidence")

            existing_ext = (
                db.query(ExtractedData).filter(ExtractedData.document_id == doc_row.id).first()
            )
            if existing_ext:
                existing_ext.raw_text = ed.get("raw_text", "")
                existing_ext.structured_json = st
                existing_ext.inferred_fields_json = ed.get("inferred_fields")
                existing_ext.missing_fields_json = ed.get("missing_fields")
                existing_ext.discrepancies_json = ed.get("discrepancies")
                existing_ext.extraction_method = ed.get("extraction_method", "unknown")
                existing_ext.confidence = float(ed.get("confidence", 0.0))
                existing_ext.requires_human_review = bool(ed.get("requires_human_review", False))
            else:
                db.add(
                    ExtractedData(
                        id=f"EXT-{uuid.uuid4().hex[:10].upper()}",
                        document_id=doc_row.id,
                        raw_text=ed.get("raw_text", ""),
                        structured_json=st,
                        inferred_fields_json=ed.get("inferred_fields"),
                        missing_fields_json=ed.get("missing_fields"),
                        discrepancies_json=ed.get("discrepancies"),
                        extraction_method=ed.get("extraction_method", "unknown"),
                        confidence=float(ed.get("confidence", 0.0)),
                        requires_human_review=bool(ed.get("requires_human_review", False)),
                    )
                )

    # Patients
    patient_id_map: dict[str, str] = {}
    for p in result.get("patients", []):
        pid = f"PAT-{case.id[:6]}-{p['patient_key']}"
        patient_id_map[p["patient_key"]] = pid
        db.add(
            Patient(
                id=pid,
                case_id=case.id,
                patient_key=p["patient_key"],
                full_name=p["full_name"],
                relationship_role=p.get("relationship_role"),
                primary_policy_id=p.get("primary_policy_id"),
                secondary_policy_id=p.get("secondary_policy_id"),
                cob_rationale=p.get("cob_rationale"),
            )
        )
    db.flush()

    # Claims, EOBs, Financial Calculations
    for s in result.get("settlements", []):
        pkey = s["patient_key"]
        db_patient_id = patient_id_map.get(pkey)
        if not db_patient_id:
            continue
        peob = s["primary_eob"]
        seob = s["secondary_eob"]
        claim_id = s.get("claim_id") or f"CLM-{uuid.uuid4().hex[:8].upper()}"

        db.add(
            Claim(
                claim_id=claim_id,
                case_id=case.id,
                patient_id=db_patient_id,
                medical_event=s["medical_event"],
                service_type="INPATIENT_SURGERY" if pkey == "PAT-AARAV" else "OUTPATIENT_PT",
                primary_policy_id=s["primary_policy_id"],
                secondary_policy_id=s["secondary_policy_id"],
                status="COORDINATED",
                billed_amount=Decimal(str(s["billed_amount"])),
                allowed_amount=Decimal(str(peob["allowed_amount"])),
                primary_payment=Decimal(str(peob["primary_payment"])),
                secondary_payment=Decimal(str(seob["secondary_payment"])),
                patient_responsibility=Decimal(str(s["dual_patient_liability"])),
                claim_payload_json=s,
            )
        )
        db.flush()

        db.add(
            EOBRecord(
                eob_id=peob["eob_id"],
                claim_id=claim_id,
                insurer_id=peob["insurer_id"],
                policy_id=peob["policy_id"],
                adjudication_order="PRIMARY",
                billed_amount=Decimal(str(peob["billed_amount"])),
                allowed_amount=Decimal(str(peob["allowed_amount"])),
                excluded_amount=Decimal(str(peob["excluded_amount"])),
                deductible_applied=Decimal(str(peob["deductible_applied"])),
                coinsurance_applied=Decimal(str(peob["coinsurance_applied"])),
                copayment_applied=Decimal(str(peob.get("copayment_applied", "0.00"))),
                insurer_payment=Decimal(str(peob["primary_payment"])),
                patient_responsibility=Decimal(str(peob["patient_responsibility"])),
                adjustment_reasons_json=peob.get("adjustment_reasons", []),
                raw_eob_json=peob,
            )
        )
        db.add(
            EOBRecord(
                eob_id=seob["eob_id"],
                claim_id=claim_id,
                insurer_id=seob["insurer_id"],
                policy_id=seob["policy_id"],
                adjudication_order="SECONDARY",
                billed_amount=Decimal(str(seob["billed_amount"])),
                allowed_amount=Decimal(str(seob["allowed_amount"])),
                excluded_amount=Decimal(str(seob["excluded_amount"])),
                deductible_applied=Decimal(str(seob["deductible_applied"])),
                coinsurance_applied=Decimal(str(seob["coinsurance_applied"])),
                copayment_applied=Decimal(str(seob.get("copayment_applied", "0.00"))),
                insurer_payment=Decimal(str(seob["secondary_payment"])),
                patient_responsibility=Decimal(str(seob["patient_responsibility"])),
                adjustment_reasons_json=seob.get("adjustment_reasons", []),
                raw_eob_json=seob,
            )
        )
        db.add(
            FinancialCalculation(
                id=f"FIN-{uuid.uuid4().hex[:10].upper()}",
                case_id=case.id,
                patient_key=pkey,
                claim_id=claim_id,
                baseline_patient_liability=Decimal(str(s["baseline_patient_liability"])),
                dual_patient_liability=Decimal(str(s["dual_patient_liability"])),
                patient_savings=Decimal(str(s["patient_savings"])),
                accounting_equation_valid=bool(s["accounting_equation_valid"]),
                calculation_json=s,
            )
        )

    # Agent Executions
    for ev in result.get("trace_events", []):
        db.add(
            AgentExecution(
                case_id=case.id,
                agent_name=ev["agent_name"],
                node_name=ev["node_name"],
                status=ev["status"],
                tool_called=ev.get("tool_called"),
                input_summary=ev.get("input_summary"),
                output_summary=ev.get("output_summary"),
                decision=ev.get("decision"),
                validation_status=ev.get("validation_status"),
                retry_count=int(ev.get("retry_count", 0)),
                error_message=ev.get("error_message"),
                metadata_json=ev,
            )
        )

    # Generated Docs
    for gd in result.get("generated_documents", []):
        db.add(
            GeneratedDocument(
                id=gd["id"],
                case_id=case.id,
                doc_category=gd["doc_category"],
                title=gd["title"],
                patient_key=gd.get("patient_key"),
                insurer_id=gd.get("insurer_id"),
                file_path=gd["file_path"],
                mime_type=gd["mime_type"],
                is_draft=bool(gd.get("is_draft", True)),
                metadata_json=gd,
            )
        )

    db.commit()


def _serialize_case(db: Session, case: CaseRun) -> dict[str, Any]:
    docs = db.query(Document).filter(Document.case_id == case.id).all()
    doc_list = []
    for d in docs:
        ext = d.extracted_data
        doc_list.append(
            {
                "document_id": d.id,
                "original_filename": d.original_filename,
                "file_type": d.file_type,
                "file_size_bytes": d.file_size_bytes,
                "sha256_hash": d.sha256_hash,
                "is_synthetic_fixture": d.is_synthetic_fixture,
                "document_type": d.document_type,
                "patient_id": d.patient_id,
                "medical_event": d.medical_event,
                "classification_confidence": d.classification_confidence,
                "extracted": {
                    "raw_text": ext.raw_text if ext else "",
                    "structured": ext.structured_json if ext else {},
                    "inferred_fields": ext.inferred_fields_json if ext else {},
                    "missing_fields": ext.missing_fields_json if ext else [],
                    "discrepancies": ext.discrepancies_json if ext else [],
                    "manual_overrides": ext.manual_overrides_json if ext else {},
                    "extraction_method": ext.extraction_method if ext else None,
                    "confidence": ext.confidence if ext else 0.0,
                    "requires_human_review": ext.requires_human_review if ext else False,
                }
                if ext
                else None,
            }
        )

    patients = [
        {
            "patient_key": p.patient_key,
            "full_name": p.full_name,
            "relationship_role": p.relationship_role,
            "primary_policy_id": p.primary_policy_id,
            "secondary_policy_id": p.secondary_policy_id,
            "cob_rationale": p.cob_rationale,
        }
        for p in db.query(Patient).filter(Patient.case_id == case.id).all()
    ]

    calcs = [
        c.calculation_json
        for c in db.query(FinancialCalculation).filter(FinancialCalculation.case_id == case.id).all()
    ]

    traces = [
        {
            "id": t.id,
            "agent_name": t.agent_name,
            "node_name": t.node_name,
            "status": t.status,
            "tool_called": t.tool_called,
            "input_summary": t.input_summary,
            "output_summary": t.output_summary,
            "decision": t.decision,
            "validation_status": t.validation_status,
            "retry_count": t.retry_count,
            "error_message": t.error_message,
            "timestamp": t.created_at.isoformat() if t.created_at else None,
        }
        for t in db.query(AgentExecution)
        .filter(AgentExecution.case_id == case.id)
        .order_by(AgentExecution.id.asc())
        .all()
    ]

    gen_docs = [
        {
            "id": g.id,
            "doc_category": g.doc_category,
            "title": g.title,
            "patient_key": g.patient_key,
            "insurer_id": g.insurer_id,
            "mime_type": g.mime_type,
            "is_draft": g.is_draft,
            "download_url": f"/api/cases/{case.id}/documents/{g.id}/download",
            "preview_url": f"/api/cases/{case.id}/documents/{g.id}/preview",
        }
        for g in db.query(GeneratedDocument).filter(GeneratedDocument.case_id == case.id).all()
    ]

    reviews = [
        {
            "id": r.id,
            "checkpoint_type": r.checkpoint_type,
            "action": r.action,
            "reviewer_note": r.reviewer_note,
            "corrections": r.corrections_json,
            "timestamp": r.created_at.isoformat() if r.created_at else None,
        }
        for r in db.query(HumanReviewAction)
        .filter(HumanReviewAction.case_id == case.id)
        .order_by(HumanReviewAction.id.asc())
        .all()
    ]

    wf = case.workflow_state_json or {}
    return {
        "case_id": case.id,
        "title": case.title,
        "scenario_id": case.scenario_id,
        "status": case.status,
        "user_query": case.user_query,
        "requires_human_review": case.requires_human_review,
        "human_review_resolved": case.human_review_resolved,
        "created_at": case.created_at.isoformat() if case.created_at else None,
        "updated_at": case.updated_at.isoformat() if case.updated_at else None,
        "documents": doc_list,
        "patients": patients,
        "settlements": calcs,
        "trace_events": traces,
        "generated_documents": gen_docs,
        "human_review_actions": reviews,
        "cob_decisions": wf.get("cob_decisions", {}),
        "eligibility_results": wf.get("eligibility_results", {}),
        "preauth_records": wf.get("preauth_records", []),
        "audio_briefings": wf.get("audio_briefings", {}),
        "evidence_trail": wf.get("evidence_trail", []),
        "conflicts_detected": wf.get("conflicts_detected", []),
        "missing_info_flags": wf.get("missing_info_flags", []),
        "pending_primary_eob": wf.get("pending_primary_eob", False),
        "human_review_reasons": wf.get("human_review_reasons", []),
        "coverage_score": case.coverage_score_json,
        "readiness_checklist": case.readiness_checklist_json or [],
    }


def _run_langgraph_for_case(
    db: Session,
    case: CaseRun,
    *,
    strict_human_review: bool = False,
    human_review_approved: bool = False,
) -> dict[str, Any]:
    reg = get_insurance_registry()
    reg.apply_scenario(case.scenario_id)

    docs = db.query(Document).filter(Document.case_id == case.id).all()
    if not docs:
        raise HTTPException(status_code=400, detail="No documents attached to this case.")

    manual_overrides: dict[str, Any] = {}
    input_files: list[dict[str, Any]] = []
    for d in docs:
        if d.extracted_data and d.extracted_data.manual_overrides_json:
            manual_overrides[d.id] = d.extracted_data.manual_overrides_json
        input_files.append(
            {
                "document_id": d.id,
                "path": d.stored_path,
                "original_filename": d.original_filename,
                "is_synthetic_fixture": d.is_synthetic_fixture,
            }
        )

    settings = get_settings()
    app_graph = build_duco_workflow()
    result = app_graph.invoke(
        {
            "case_id": case.id,
            "scenario_id": case.scenario_id,
            "user_query": case.user_query or "",
            "strict_human_review": strict_human_review,
            "human_review_approved": human_review_approved,
            "manual_overrides": manual_overrides,
            "max_retries": settings.workflow_max_retries,
            "retry_counts": {},
            "input_files": input_files,
        }
    )
    _persist_workflow_outputs(db, case, result)
    return _serialize_case(db, case)


class CreateCaseRequest(BaseModel):
    title: str = "Aarav & Priya Dual Insurance Coordination"
    scenario_id: str = "default_mumbai_dual"
    user_query: str = ""


class AnalyzeRequest(BaseModel):
    scenario_id: Optional[str] = None
    strict_human_review: bool = False
    user_query: Optional[str] = None


class ManualOverrideRequest(BaseModel):
    corrections: dict[str, Any]
    rerun_workflow: bool = True


class HumanReviewRequest(BaseModel):
    action: str = Field(..., pattern="^(APPROVED|CORRECTED|REJECTED)$")
    reviewer_note: str = ""
    corrections: dict[str, Any] = Field(default_factory=dict)


class WhatIfRequest(BaseModel):
    patient_key: str = "PAT-AARAV"
    primary_deductible_satisfied_ytd: str = "5000.00"
    secondary_deductible_rollover_rule: str = "partial_credit"
    secondary_deductible_credit_ratio: str = "0.50"
    secondary_cob_method: str = "remaining_cost_sharing"
    allowed_ratio: str = "1.00"
    exclude_meniscectomy_primary: bool = False


@router.get("")
def list_cases(db: Session = Depends(get_db)) -> dict[str, Any]:
    cases = db.query(CaseRun).order_by(CaseRun.created_at.desc()).all()
    return {
        "cases": [
            {
                "case_id": c.id,
                "title": c.title,
                "scenario_id": c.scenario_id,
                "status": c.status,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in cases
        ]
    }


@router.post("")
def create_case(req: CreateCaseRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    case_id = f"CASE-{uuid.uuid4().hex[:8].upper()}"
    case = CaseRun(
        id=case_id,
        title=req.title,
        scenario_id=req.scenario_id,
        user_query=req.user_query,
        status="CREATED",
    )
    db.add(case)
    db.commit()
    db.refresh(case)
    return _serialize_case(db, case)


@router.post("/load-synthetic-demo")
def load_synthetic_demo_case(
    scenario_id: str = "default_mumbai_dual",
    auto_analyze: bool = False,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Create a case pre-populated with the 4 synthetic test fixtures (clearly marked
    is_synthetic_fixture=True) for immediate reproducible demonstration.
    """
    settings = get_settings()
    synth_dir = BASE_DIR / "fixtures" / "synthetic"
    expected_files = [
        "priya_pt_invoice.png",
        "aarav_mri_report.pdf",
        "surgeon_estimate.jpg",
        "user_query.txt",
    ]
    for fname in expected_files:
        if not (synth_dir / fname).exists():
            raise HTTPException(status_code=500, detail=f"Synthetic fixture missing: {fname}")

    case_id = f"CASE-{uuid.uuid4().hex[:8].upper()}"
    case_upload_dir = Path(settings.uploads_dir) / case_id
    case_upload_dir.mkdir(parents=True, exist_ok=True)

    query_text = (synth_dir / "user_query.txt").read_text(encoding="utf-8")
    case = CaseRun(
        id=case_id,
        title="Aarav & Priya Sen — Mumbai Dual Coverage (Synthetic Fixtures)",
        scenario_id=scenario_id,
        user_query=query_text,
        status="FILES_UPLOADED",
    )
    db.add(case)
    db.flush()

    for fname in expected_files:
        src = synth_dir / fname
        dest = case_upload_dir / fname
        shutil.copy2(src, dest)
        db.add(
            Document(
                id=f"DOC-{uuid.uuid4().hex[:8].upper()}",
                case_id=case_id,
                original_filename=fname,
                stored_path=str(dest),
                file_type=src.suffix.lower().lstrip("."),
                file_size_bytes=dest.stat().st_size,
                sha256_hash=compute_sha256(dest),
                is_synthetic_fixture=True,
            )
        )
    db.commit()
    db.refresh(case)

    if auto_analyze:
        return _run_langgraph_for_case(db, case)
    return _serialize_case(db, case)


@router.post("/{case_id}/upload")
async def upload_documents(
    case_id: str,
    files: list[UploadFile] = File(...),
    user_query: str = Form(default=""),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    case = db.query(CaseRun).filter(CaseRun.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    if user_query:
        case.user_query = user_query

    case_upload_dir = Path(settings.uploads_dir) / case_id
    case_upload_dir.mkdir(parents=True, exist_ok=True)
    max_bytes = settings.max_upload_size_mb * 1024 * 1024

    for upload in files:
        safe_name = _safe_filename(upload.filename or "document.bin")
        ext = Path(safe_name).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
            )
        content = await upload.read()
        if len(content) > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"File '{safe_name}' exceeds {settings.max_upload_size_mb} MB limit.",
            )

        dest = (case_upload_dir / f"{uuid.uuid4().hex[:6]}_{safe_name}").resolve()
        if not dest.is_relative_to(case_upload_dir.resolve()):
            raise HTTPException(status_code=400, detail="Invalid upload path")
        dest.write_bytes(content)

        if ext == ".txt" and not case.user_query:
            case.user_query = content.decode("utf-8", errors="replace")

        db.add(
            Document(
                id=f"DOC-{uuid.uuid4().hex[:8].upper()}",
                case_id=case_id,
                original_filename=safe_name,
                stored_path=str(dest),
                file_type=ext.lstrip("."),
                file_size_bytes=len(content),
                sha256_hash=compute_sha256(dest),
                is_synthetic_fixture=False,
            )
        )

    case.status = "FILES_UPLOADED"
    db.commit()
    db.refresh(case)
    return _serialize_case(db, case)


@router.post("/{case_id}/analyze")
def analyze_case(
    case_id: str,
    req: AnalyzeRequest = AnalyzeRequest(),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    case = db.query(CaseRun).filter(CaseRun.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    if req.scenario_id:
        case.scenario_id = req.scenario_id
    if req.user_query:
        case.user_query = req.user_query
    db.commit()
    return _run_langgraph_for_case(
        db,
        case,
        strict_human_review=req.strict_human_review,
        human_review_approved=case.human_review_resolved,
    )


@router.get("/{case_id}")
def get_case(case_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    case = db.query(CaseRun).filter(CaseRun.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return _serialize_case(db, case)


@router.patch("/{case_id}/documents/{document_id}/override")
def manual_override_document(
    case_id: str,
    document_id: str,
    req: ManualOverrideRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    case = db.query(CaseRun).filter(CaseRun.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.case_id == case_id)
        .first()
    )
    if not doc or not doc.extracted_data:
        raise HTTPException(status_code=404, detail="Document extraction not found")

    existing = dict(doc.extracted_data.manual_overrides_json or {})
    existing.update(req.corrections)
    doc.extracted_data.manual_overrides_json = existing
    db.add(
        HumanReviewAction(
            case_id=case_id,
            checkpoint_type="FIELD_CORRECTION",
            action="CORRECTED",
            reviewer_note=f"Manual correction applied to {doc.original_filename}",
            corrections_json=req.corrections,
        )
    )
    db.commit()

    if req.rerun_workflow:
        return _run_langgraph_for_case(db, case, human_review_approved=case.human_review_resolved)
    return _serialize_case(db, case)


@router.post("/{case_id}/human-review")
def submit_human_review(
    case_id: str,
    req: HumanReviewRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    case = db.query(CaseRun).filter(CaseRun.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    if req.corrections:
        for doc_id, corr in req.corrections.items():
            doc = (
                db.query(Document)
                .filter(Document.id == doc_id, Document.case_id == case_id)
                .first()
            )
            if doc and doc.extracted_data and isinstance(corr, dict):
                ov = dict(doc.extracted_data.manual_overrides_json or {})
                ov.update(corr)
                doc.extracted_data.manual_overrides_json = ov

    db.add(
        HumanReviewAction(
            case_id=case_id,
            checkpoint_type="WORKFLOW_CHECKPOINT",
            action=req.action,
            reviewer_note=req.reviewer_note,
            corrections_json=req.corrections,
        )
    )

    if req.action in ("APPROVED", "CORRECTED"):
        case.human_review_resolved = True
        case.requires_human_review = False
        db.commit()
        return _run_langgraph_for_case(db, case, strict_human_review=False, human_review_approved=True)

    case.status = "REJECTED_BY_REVIEWER"
    db.commit()
    return _serialize_case(db, case)


@router.post("/{case_id}/what-if")
def simulate_what_if(
    case_id: str,
    req: WhatIfRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Real-time deterministic What-If financial simulator.
    Evaluates parameter changes without mutating persisted case settlements.
    """
    case = db.query(CaseRun).filter(CaseRun.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    reg = get_insurance_registry()
    reg.apply_scenario("default_mumbai_dual")

    if req.patient_key == "PAT-AARAV":
        prim_pid, sec_pid, svc_type = "PLAN-B-INS2", "PLAN-A-INS1", "INPATIENT_SURGERY"
        pname = "Aarav Sen"
        event = "Upcoming ACL Reconstruction Surgery"
        lines = [
            ProcedureLineInput(cpt_code="29888", description="Arthroscopically aided ACL reconstruction", billed_amount=Decimal("350000.00")),
            ProcedureLineInput(cpt_code="29881", description="Knee arthroscopy with meniscectomy", billed_amount=Decimal("100000.00")),
        ]
    else:
        prim_pid, sec_pid, svc_type = "PLAN-A-INS1", "PLAN-B-INS2", "OUTPATIENT_PT"
        pname = "Priya Sen"
        event = "Completed Physical Therapy for Chronic Back Pain"
        lines = [
            ProcedureLineInput(cpt_code="97161", description="Physical therapy evaluation", billed_amount=Decimal("5000.00"), service_type="OUTPATIENT_PT"),
            ProcedureLineInput(cpt_code="97110", description="Therapeutic exercises", billed_amount=Decimal("25000.00"), service_type="OUTPATIENT_PT"),
        ]

    prim_profile: PolicyFinancialProfile = reg.get_service_for_policy(prim_pid).build_financial_profile(req.patient_key, svc_type)
    sec_profile: PolicyFinancialProfile = reg.get_service_for_policy(sec_pid).build_financial_profile(req.patient_key, svc_type)

    # Apply What-If overrides deterministically
    prim_cov = dict(prim_profile.procedure_coverage)
    sec_cov = dict(sec_profile.procedure_coverage)
    allowed_ratio = str(Decimal(req.allowed_ratio))
    for code in [l.cpt_code for l in lines]:
        p_entry = dict(prim_cov.get(code, {"covered": True, "allowed_ratio": "1.00"}))
        p_entry["allowed_ratio"] = allowed_ratio
        if code == "29881" and req.exclude_meniscectomy_primary:
            p_entry["covered"] = False
            p_entry["allowed_ratio"] = "0.00"
        prim_cov[code] = p_entry

        s_entry = dict(sec_cov.get(code, {"covered": True, "allowed_ratio": "1.00"}))
        s_entry["allowed_ratio"] = allowed_ratio
        sec_cov[code] = s_entry

    prim_profile = prim_profile.model_copy(
        update={
            "deductible_satisfied_ytd": to_money(req.primary_deductible_satisfied_ytd),
            "procedure_coverage": prim_cov,
        }
    )
    sec_profile = sec_profile.model_copy(
        update={
            "deductible_rollover_rule": req.secondary_deductible_rollover_rule,
            "deductible_credit_ratio": Decimal(req.secondary_deductible_credit_ratio),
            "secondary_cob_method": req.secondary_cob_method,
            "procedure_coverage": sec_cov,
        }
    )

    sim_result = run_coordinated_settlement(
        patient_key=req.patient_key,
        patient_name=pname,
        medical_event=event,
        lines=lines,
        primary_policy=prim_profile,
        secondary_policy=sec_profile,
    )
    return json.loads(sim_result.model_dump_json())


@router.delete("/{case_id}")
def delete_case(case_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Data-retention & deletion control removing DB records and stored uploaded/generated files."""
    settings = get_settings()
    case = db.query(CaseRun).filter(CaseRun.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    db.delete(case)
    db.commit()

    for base_dir in (settings.uploads_dir, settings.reports_dir, settings.audio_dir):
        target = (Path(base_dir) / case_id).resolve()
        if target.exists() and target.is_relative_to(Path(base_dir).resolve()):
            shutil.rmtree(target, ignore_errors=True)

    return {"deleted": True, "case_id": case_id}
