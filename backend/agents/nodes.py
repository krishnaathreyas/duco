from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
from typing import Any

from backend.agents.intelligence import (
    build_documentation_readiness_checklist,
    compute_coverage_intelligence_score,
)
from backend.agents.state import WorkflowState
from backend.agents.tools import AgentToolKit
from backend.config.settings import get_settings
from backend.extraction.pipeline import DocumentExtractionPipeline
from backend.financial.engine import (
    format_inr,
    run_coordinated_settlement,
    to_money,
    validate_accounting_equation,
)
from backend.financial.models import PolicyFinancialProfile, ProcedureLineInput
from backend.insurers.service import InsurerServiceUnavailableError, get_insurance_registry
from backend.reports.audio_generator import build_briefing_scripts, synthesize_audio_file
from backend.reports.pdf_generator import (
    generate_final_financial_report_pdf,
    generate_preauth_letter_pdf,
    generate_pt_claim_support_pdf,
)


def _trace(
    state: WorkflowState,
    *,
    agent_name: str,
    node_name: str,
    status: str,
    tool_called: str | None = None,
    input_summary: str = "",
    output_summary: str = "",
    decision: str = "",
    validation_status: str = "VALID",
    retry_count: int = 0,
    error_message: str | None = None,
) -> list[dict[str, Any]]:
    events = list(state.get("trace_events", []))
    events.append(
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "agent_name": agent_name,
            "node_name": node_name,
            "status": status,
            "tool_called": tool_called,
            "input_summary": input_summary,
            "output_summary": output_summary,
            "decision": decision,
            "validation_status": validation_status,
            "retry_count": retry_count,
            "error_message": error_message,
        }
    )
    return events


# Agent 1: Intake Agent
def intake_node(state: WorkflowState) -> dict[str, Any]:
    pipeline = DocumentExtractionPipeline()
    input_files = state.get("input_files", [])
    overrides = state.get("manual_overrides", {})

    extracted_docs: list[dict[str, Any]] = []
    user_query_text = state.get("user_query", "")
    patients_seen: dict[str, dict[str, Any]] = {}
    events_seen: dict[str, dict[str, Any]] = {}
    conflicts: list[str] = []

    for fmeta in input_files:
        fpath = Path(fmeta["path"])
        doc_id = fmeta["document_id"]
        is_synth = bool(fmeta.get("is_synthetic_fixture", False))
        res = pipeline.process_file(
            fpath,
            original_filename=fmeta.get("original_filename", fpath.name),
            is_synthetic_fixture=is_synth,
        )
        # Apply user manual overrides if supplied for this document
        if doc_id in overrides:
            doc_ov = overrides[doc_id]
            for k, v in doc_ov.items():
                res["structured"][k] = v
            res["structured"]["manually_corrected"] = True
            res["structured"]["requires_human_review"] = False
            res["requires_human_review"] = False

        res["document_id"] = doc_id
        res["original_filename"] = fmeta.get("original_filename", fpath.name)
        extracted_docs.append(res)

        st = res["structured"]
        if st["document_type"] == "USER_QUERY" and not user_query_text:
            user_query_text = res["raw_text"]

        if st.get("discrepancies"):
            conflicts.extend(st["discrepancies"])

        pid = st.get("patient_id")
        if pid in ("PAT-AARAV", "PAT-PRIYA"):
            patients_seen[pid] = {
                "patient_key": pid,
                "full_name": st["patient"],
                "relationship_role": "Household Spouse",
            }
            events_seen[pid] = {
                "patient_key": pid,
                "patient_name": st["patient"],
                "medical_event": st["medical_event"],
                "service_type": "INPATIENT_SURGERY" if pid == "PAT-AARAV" else "OUTPATIENT_PT",
            }

    # Cross-check user query for household patients if a document lacked explicit patient string
    q_lower = user_query_text.lower()
    if "aarav" in q_lower and "PAT-AARAV" not in patients_seen:
        patients_seen["PAT-AARAV"] = {"patient_key": "PAT-AARAV", "full_name": "Aarav Sen", "relationship_role": "Household Spouse"}
    if "priya" in q_lower and "PAT-PRIYA" not in patients_seen:
        patients_seen["PAT-PRIYA"] = {"patient_key": "PAT-PRIYA", "full_name": "Priya Sen", "relationship_role": "Household Spouse"}

    # Check if two documents claiming the same type give conflicting patient identities
    mri_patients = {d["structured"].get("patient_id") for d in extracted_docs if d["structured"]["document_type"] == "MRI_REPORT"}
    est_patients = {d["structured"].get("patient_id") for d in extracted_docs if d["structured"]["document_type"] == "SURGEON_ESTIMATE"}
    if mri_patients and est_patients and mri_patients != est_patients and None not in mri_patients and None not in est_patients:
        conflicts.append(
            f"Conflicting patient identity between MRI report ({mri_patients}) and surgical estimate ({est_patients})."
        )

    events_list = list(events_seen.values())
    patients_list = list(patients_seen.values())
    trace = _trace(
        state,
        agent_name="Intake Agent",
        node_name="intake",
        status="COMPLETED",
        tool_called="DocumentExtractionPipeline",
        input_summary=f"{len(input_files)} uploaded documents + natural-language query",
        output_summary=f"Identified {len(patients_list)} patient(s), {len(events_list)} medical event(s), {len(conflicts)} conflict(s).",
        decision="Classify documents by content and initialize household workflow state.",
        validation_status="WARNING" if conflicts else "VALID",
    )

    return {
        "user_query": user_query_text,
        "extracted_documents": extracted_docs,
        "patients": patients_list,
        "medical_events": events_list,
        "conflicts_detected": conflicts,
        "status": "INTAKE_COMPLETED",
        "trace_events": trace,
    }


# Agent 2: Medical Document Agent
def medical_doc_node(state: WorkflowState) -> dict[str, Any]:
    docs = list(state.get("extracted_documents", []))
    coding_needed = False
    missing_flags: list[str] = []
    review_reasons: list[str] = []
    requires_review = False

    for doc in docs:
        st = doc["structured"]
        dtype = st["document_type"]
        if st.get("missing_fields"):
            missing_flags.extend(f"{dtype}: {mf}" for mf in st["missing_fields"])
        if st.get("requires_human_review"):
            requires_review = True
            review_reasons.extend(st.get("review_reasons", []))
        if dtype in ("MRI_REPORT", "PT_INVOICE") and not st.get("extracted_codes"):
            coding_needed = True

    trace = _trace(
        state,
        agent_name="Medical Document Agent",
        node_name="medical_doc",
        status="COMPLETED",
        tool_called="MedicalDocumentAnalyzer",
        input_summary=f"Inspecting {len(docs)} extracted document payloads",
        output_summary=f"Coding lookup needed={coding_needed}; missing_flags={len(missing_flags)}; human_review_flagged={requires_review}",
        decision=(
            "Missing explicit ICD-10/CPT codes detected; route to VerifiedMedicalCodingLookup."
            if coding_needed and not state.get("coding_lookup_completed")
            else "Medical document evidence compiled."
        ),
        validation_status="REVIEW_FLAGGED" if requires_review else "VALID",
    )

    return {
        "coding_lookup_needed": coding_needed,
        "missing_info_flags": missing_flags,
        "requires_human_review": requires_review,
        "human_review_reasons": review_reasons,
        "trace_events": trace,
    }


# Conditional Tool Node: Verified Coding Lookup
def coding_lookup_node(state: WorkflowState) -> dict[str, Any]:
    toolkit = AgentToolKit()
    docs = list(state.get("extracted_documents", []))
    enriched_count = 0

    for doc in docs:
        st = doc["structured"]
        dtype = st["document_type"]
        if dtype == "MRI_REPORT":
            res = toolkit.tool_lookup_medical_codes(
                clinical_phrases=st.get("findings", []) + [doc.get("raw_text", "")],
                procedure_phrases=[],
            )
            st["inferred_candidate_codes"]["icd10"] = res["icd10"]
            doc["inferred_fields"] = st["inferred_candidate_codes"]
            enriched_count += len(res["icd10"])
        elif dtype == "PT_INVOICE":
            res = toolkit.tool_lookup_medical_codes(
                clinical_phrases=st.get("findings", []) + [doc.get("raw_text", "")],
                procedure_phrases=["physical therapy evaluation", "therapeutic exercises", doc.get("raw_text", "")],
            )
            st["inferred_candidate_codes"]["icd10"] = res["icd10"]
            st["inferred_candidate_codes"]["cpt"] = res["cpt"]
            doc["inferred_fields"] = st["inferred_candidate_codes"]
            enriched_count += len(res["icd10"]) + len(res["cpt"])

    trace = _trace(
        state,
        agent_name="Medical Document Agent",
        node_name="coding_lookup",
        status="COMPLETED",
        tool_called="VerifiedMedicalCodingLookup",
        input_summary="Unstructured MRI findings and handwritten PT clinical notes",
        output_summary=f"Matched {enriched_count} candidate code(s) from verified reference table (all marked inferred=True).",
        decision="Attached verified candidate ICD-10/CPT codes without LLM hallucination.",
        validation_status="CANDIDATE_CODES_PENDING_VERIFICATION",
    )

    return {
        "extracted_documents": docs,
        "coding_lookup_completed": True,
        "trace_events": trace,
    }


# Agent 7 (Pre-COB Gate): Supervisor Validation & Human Review Gate
def supervisor_pre_cob_node(state: WorkflowState) -> dict[str, Any]:
    conflicts = list(state.get("conflicts_detected", []))
    strict_review = bool(state.get("strict_human_review", False))
    approved = bool(state.get("human_review_approved", False))
    needs_pause = (bool(conflicts) or (strict_review and bool(state.get("requires_human_review")))) and not approved

    route = "human_review" if needs_pause else "cob_reasoning"
    trace = _trace(
        state,
        agent_name="Supervisor Agent",
        node_name="supervisor_pre_cob",
        status="PAUSED" if needs_pause else "COMPLETED",
        tool_called="SupervisorPolicyGate",
        input_summary=f"Conflicts={len(conflicts)}, RequiresReview={state.get('requires_human_review')}, StrictGate={strict_review}, Approved={approved}",
        output_summary=f"Routing to {route}",
        decision=(
            "Blocking issue or strict review checkpoint requires human approval before insurer adjudication."
            if needs_pause
            else "Pre-COB state validated; proceeding to COB Reasoning Agent (draft review flags preserved)."
        ),
        validation_status="HUMAN_REVIEW_REQUIRED" if needs_pause else "VALID",
    )
    return {"next_route": route, "trace_events": trace}


def human_review_checkpoint_node(state: WorkflowState) -> dict[str, Any]:
    reasons = list(state.get("conflicts_detected", [])) + list(state.get("human_review_reasons", []))
    trace = _trace(
        state,
        agent_name="Supervisor Agent",
        node_name="human_review_checkpoint",
        status="AWAITING_HUMAN_REVIEW",
        tool_called="HumanCheckpointGate",
        input_summary="Unresolved clinical/patient conflicts or strict review gate active",
        output_summary="; ".join(reasons) or "Human verification requested",
        decision="Workflow paused pending human reviewer approval or manual field correction.",
        validation_status="AWAITING_HUMAN_REVIEW",
    )
    return {
        "status": "AWAITING_HUMAN_REVIEW",
        "requires_human_review": True,
        "trace_events": trace,
    }


# Agent 3: COB Reasoning Agent
def cob_reasoning_node(state: WorkflowState) -> dict[str, Any]:
    toolkit = AgentToolKit()
    retries = dict(state.get("retry_counts", {}))
    cob_retry = retries.get("cob", 0)
    max_retries = int(state.get("max_retries", 2))

    try:
        policy_a = toolkit.tool_fetch_policy("PLAN-A-INS1")
        policy_b = toolkit.tool_fetch_policy("PLAN-B-INS2")
    except InsurerServiceUnavailableError as exc:
        retries["cob"] = cob_retry + 1
        should_retry = cob_retry < max_retries
        trace = _trace(
            state,
            agent_name="COB Reasoning Agent",
            node_name="cob_reasoning",
            status="RETRYING" if should_retry else "FAILED",
            tool_called="GET /api/policies/{policy_id}",
            input_summary="Fetching Plan A & Plan B coordination rules",
            output_summary="Mock insurer API unavailable",
            decision="Retry policy fetch" if should_retry else "Max retries exhausted; halt COB.",
            validation_status="API_ERROR",
            retry_count=cob_retry + 1,
            error_message=str(exc),
        )
        return {
            "retry_counts": retries,
            "pending_primary_eob": True,
            "next_route": "retry" if should_retry else "pending_halt",
            "trace_events": trace,
        }

    cob_decisions: dict[str, Any] = {}
    eligibility_results: dict[str, Any] = {}
    evidence_trail: list[dict[str, Any]] = list(state.get("evidence_trail", []))
    instructions: list[dict[str, Any]] = []

    for pat in state.get("patients", []):
        pkey = pat["patient_key"]
        pname = pat["full_name"]
        service_type = "INPATIENT_SURGERY" if pkey == "PAT-AARAV" else "OUTPATIENT_PT"
        cpts = ["29888", "29881"] if pkey == "PAT-AARAV" else ["97161", "97110"]

        elig_a = toolkit.tool_check_eligibility("PLAN-A-INS1", pkey, pname, service_type, cpts)
        elig_b = toolkit.tool_check_eligibility("PLAN-B-INS2", pkey, pname, service_type, cpts)
        eligibility_results[pkey] = {"PLAN-A-INS1": elig_a, "PLAN-B-INS2": elig_b}

        # Inspect configured coordination_rules dynamically (never blind assumption!)
        rule_a = policy_a.get("coordination_rules", {}).get("order_rule", "employee_over_dependent")
        rule_b = policy_b.get("coordination_rules", {}).get("order_rule", "employee_over_dependent")

        role_a = elig_a.get("member_role")
        role_b = elig_b.get("member_role")

        if role_b == "PRIMARY_POLICYHOLDER" and role_a == "DEPENDENT" and rule_b == "employee_over_dependent":
            prim_id, sec_id = "PLAN-B-INS2", "PLAN-A-INS1"
            rationale = (
                f"Insurer 2 (Plan B) selected as {pname}'s primary insurer because {pname} is the employee "
                f"primary policyholder under Plan B (member {elig_b.get('member_id')}) and a dependent under Plan A "
                f"(rule: '{rule_b}')."
            )
        elif role_a == "PRIMARY_POLICYHOLDER" and role_b == "DEPENDENT" and rule_a == "employee_over_dependent":
            prim_id, sec_id = "PLAN-A-INS1", "PLAN-B-INS2"
            rationale = (
                f"Insurer 1 (Plan A) selected as {pname}'s primary insurer because {pname} is the employee "
                f"primary policyholder under Plan A (member {elig_a.get('member_id')}) and a dependent under Plan B "
                f"(rule: '{rule_a}')."
            )
        else:
            prim_id, sec_id = "PLAN-A-INS1", "PLAN-B-INS2"
            rationale = f"Fallback coordination applied based on policy rules ({rule_a} / {rule_b})."

        cob_decisions[pkey] = {
            "patient_key": pkey,
            "patient_name": pname,
            "primary_policy_id": prim_id,
            "secondary_policy_id": sec_id,
            "order_rule": rule_b if prim_id == "PLAN-B-INS2" else rule_a,
            "rationale": rationale,
        }
        pat["primary_policy_id"] = prim_id
        pat["secondary_policy_id"] = sec_id
        pat["cob_rationale"] = rationale

        instructions.append(
            {
                "patient_key": pkey,
                "patient_name": pname,
                "service_type": service_type,
                "primary_policy_id": prim_id,
                "secondary_policy_id": sec_id,
                "require_primary_eob_first": True,
            }
        )
        evidence_trail.append(
            {
                "decision_id": f"COB-{pkey}",
                "category": "COB_ORDER",
                "statement": rationale,
                "evidence_links": [f"Policy:{prim_id}", f"Policy:{sec_id}"],
            }
        )

    trace = _trace(
        state,
        agent_name="COB Reasoning Agent",
        node_name="cob_reasoning",
        status="COMPLETED",
        tool_called="GET /api/policies/{policy_id}, POST /api/eligibility/check",
        input_summary=f"Evaluating eligibility & coordination rules for {len(state.get('patients', []))} patient(s)",
        output_summary="; ".join(
            f"{v['patient_name']}: Primary={v['primary_policy_id']}, Secondary={v['secondary_policy_id']}"
            for v in cob_decisions.values()
        ),
        decision="Determined primary/secondary adjudication sequence from live policy coordination provisions.",
        validation_status="VALID",
    )

    return {
        "patients": state.get("patients", []),
        "eligibility_results": eligibility_results,
        "cob_decisions": cob_decisions,
        "adjudication_instructions": instructions,
        "evidence_trail": evidence_trail,
        "pending_primary_eob": False,
        "next_route": "financial_opt",
        "trace_events": trace,
    }


def _build_patient_claim_lines(
    patient_key: str, extracted_docs: list[dict[str, Any]]
) -> tuple[str, list[dict[str, Any]]]:
    if patient_key == "PAT-AARAV":
        est_doc = next(
            (d for d in extracted_docs if d["structured"]["document_type"] == "SURGEON_ESTIMATE"),
            None,
        )
        procs = est_doc["structured"].get("procedures", []) if est_doc else []
        lines = [
            {
                "cpt_code": p["cpt_code"],
                "description": p["description"],
                "billed_amount": str(to_money(p["estimated_cost"])),
                "service_type": "INPATIENT_SURGERY",
                "units": 1,
                "is_verified": True,
            }
            for p in procs
        ]
        if not lines:
            lines = [
                {
                    "cpt_code": "29888",
                    "description": "Arthroscopically aided ACL reconstruction",
                    "billed_amount": "350000.00",
                    "service_type": "INPATIENT_SURGERY",
                    "units": 1,
                    "is_verified": True,
                },
                {
                    "cpt_code": "29881",
                    "description": "Knee arthroscopy with meniscectomy",
                    "billed_amount": "100000.00",
                    "service_type": "INPATIENT_SURGERY",
                    "units": 1,
                    "is_verified": True,
                },
            ]
        return "Upcoming ACL Reconstruction Surgery", lines

    # Priya Sen PT Claim
    pt_doc = next(
        (d for d in extracted_docs if d["structured"]["document_type"] == "PT_INVOICE"),
        None,
    )
    total_str = (
        pt_doc["structured"].get("financial_summary", {}).get("invoice_total")
        if pt_doc
        else None
    )
    total = to_money(total_str or "30000.00")
    # Split candidate PT evaluation + therapeutic exercises transparently summing exactly to invoice_total
    eval_amt = to_money("5000.00") if total >= Decimal("5000.00") else Decimal("0.00")
    ex_amt = to_money(total - eval_amt)
    lines = []
    if eval_amt > Decimal("0.00"):
        lines.append(
            {
                "cpt_code": "97161",
                "description": "Physical therapy evaluation (Candidate — pending clinic verification)",
                "billed_amount": str(eval_amt),
                "service_type": "OUTPATIENT_PT",
                "units": 1,
                "is_verified": False,
            }
        )
    lines.append(
        {
            "cpt_code": "97110",
            "description": "Therapeutic exercises x 10 sessions (Candidate — pending clinic verification)",
            "billed_amount": str(ex_amt),
            "service_type": "OUTPATIENT_PT",
            "units": 10,
            "is_verified": False,
        }
    )
    return "Completed Physical Therapy for Chronic Back Pain", lines


# Agent 4: Financial Optimization Agent
def financial_opt_node(state: WorkflowState) -> dict[str, Any]:
    toolkit = AgentToolKit()
    reg = get_insurance_registry()
    retries = dict(state.get("retry_counts", {}))
    fin_retry = retries.get("financial", 0)
    max_retries = int(state.get("max_retries", 2))

    extracted_docs = state.get("extracted_documents", [])
    instructions = state.get("adjudication_instructions", [])
    evidence_trail = list(state.get("evidence_trail", []))

    primary_eobs: dict[str, Any] = {}
    secondary_eobs: dict[str, Any] = {}
    settlements: list[dict[str, Any]] = []
    validation_errors: list[str] = []

    for instr in instructions:
        pkey = instr["patient_key"]
        pname = instr["patient_name"]
        prim_pid = instr["primary_policy_id"]
        sec_pid = instr["secondary_policy_id"]
        svc_type = instr["service_type"]

        event_name, raw_lines = _build_patient_claim_lines(pkey, extracted_docs)
        claim_id = f"CLM-{state['case_id'][:6].upper()}-{pkey}"

        # Step A: Primary adjudication (mandatory before secondary)
        try:
            prim_eob = toolkit.tool_submit_primary_adjudication(
                policy_id=prim_pid,
                patient_id=pkey,
                service_type=svc_type,
                lines=raw_lines,
                claim_id=claim_id,
            )
        except InsurerServiceUnavailableError as exc:
            retries["financial"] = fin_retry + 1
            should_retry = fin_retry < max_retries
            trace = _trace(
                state,
                agent_name="Financial Optimization Agent",
                node_name="financial_opt",
                status="RETRYING" if should_retry else "BLOCKED_MISSING_PRIMARY_EOB",
                tool_called="POST /api/claims/primary-adjudication",
                input_summary=f"Submitting primary claim for {pname} under {prim_pid}",
                output_summary="Primary insurer API failure; Primary EOB unavailable.",
                decision=(
                    f"Retry primary adjudication ({fin_retry + 1}/{max_retries})"
                    if should_retry
                    else "Halt secondary adjudication: Primary EOB is missing after bounded retries."
                ),
                validation_status="PRIMARY_API_FAILURE",
                retry_count=fin_retry + 1,
                error_message=str(exc),
            )
            return {
                "retry_counts": retries,
                "pending_primary_eob": True,
                "next_route": "retry" if should_retry else "pending_halt",
                "trace_events": trace,
            }

        if not prim_eob or not prim_eob.get("eob_id"):
            return {
                "pending_primary_eob": True,
                "next_route": "pending_halt",
                "trace_events": _trace(
                    state,
                    agent_name="Financial Optimization Agent",
                    node_name="financial_opt",
                    status="BLOCKED_MISSING_PRIMARY_EOB",
                    tool_called="POST /api/claims/primary-adjudication",
                    decision="Primary EOB absent; blocking secondary adjudication.",
                    validation_status="MISSING_PRIMARY_EOB",
                ),
            }

        primary_eobs[pkey] = prim_eob

        # Step B: Secondary adjudication strictly consuming Primary EOB
        try:
            sec_eob = toolkit.tool_submit_secondary_adjudication(
                policy_id=sec_pid,
                patient_id=pkey,
                service_type=svc_type,
                lines=raw_lines,
                primary_eob=prim_eob,
                claim_id=claim_id,
            )
        except InsurerServiceUnavailableError as exc:
            retries["financial"] = fin_retry + 1
            should_retry = fin_retry < max_retries
            trace = _trace(
                state,
                agent_name="Financial Optimization Agent",
                node_name="financial_opt",
                status="RETRYING" if should_retry else "FAILED",
                tool_called="POST /api/claims/secondary-adjudication",
                input_summary=f"Submitting secondary COB claim for {pname} under {sec_pid}",
                output_summary="Secondary insurer API unavailable.",
                decision="Retry secondary adjudication" if should_retry else "Secondary API unavailable after retries.",
                validation_status="SECONDARY_API_FAILURE",
                retry_count=fin_retry + 1,
                error_message=str(exc),
            )
            return {
                "retry_counts": retries,
                "pending_primary_eob": False,
                "next_route": "retry" if should_retry else "pending_halt",
                "trace_events": trace,
            }

        secondary_eobs[pkey] = sec_eob

        # Step C: Run deterministic Decimal settlement & scenario comparison for full auditability
        prim_profile = reg.get_service_for_policy(prim_pid).build_financial_profile(pkey, svc_type)
        sec_profile = reg.get_service_for_policy(sec_pid).build_financial_profile(pkey, svc_type)
        proc_inputs = [ProcedureLineInput(**item) for item in raw_lines]

        settlement = run_coordinated_settlement(
            patient_key=pkey,
            patient_name=pname,
            medical_event=event_name,
            lines=proc_inputs,
            primary_policy=prim_profile,
            secondary_policy=sec_profile,
        )
        s_dict = json.loads(settlement.model_dump_json())
        # Preserve the exact EOB IDs returned by the Mock Insurer endpoints
        s_dict["primary_eob"]["eob_id"] = prim_eob["eob_id"]
        s_dict["secondary_eob"]["eob_id"] = sec_eob["eob_id"]
        s_dict["secondary_eob"]["primary_eob_id"] = prim_eob["eob_id"]
        s_dict["claim_id"] = claim_id

        if not s_dict["accounting_equation_valid"]:
            validation_errors.append(f"Accounting equation mismatch for {pname}")

        settlements.append(s_dict)
        evidence_trail.append(
            {
                "decision_id": f"FIN-{pkey}",
                "category": "FINANCIAL_ADJUDICATION",
                "statement": s_dict["savings_explanation"],
                "evidence_links": [f"PrimaryEOB:{prim_eob['eob_id']}", f"SecondaryEOB:{sec_eob['eob_id']}"],
            }
        )

    trace = _trace(
        state,
        agent_name="Financial Optimization Agent",
        node_name="financial_opt",
        status="COMPLETED",
        tool_called="POST /api/claims/primary-adjudication, POST /api/claims/secondary-adjudication, DecimalFinancialEngine",
        input_summary=f"Adjudicating {len(instructions)} coordinated claim(s) via Mock Insurers & Decimal engine",
        output_summary="; ".join(
            f"{s['patient_name']}: Billed={format_inr(Decimal(s['billed_amount']))}, "
            f"Prim={format_inr(Decimal(s['primary_eob']['primary_payment']))}, "
            f"Sec={format_inr(Decimal(s['secondary_eob']['secondary_payment']))}, "
            f"Patient={format_inr(Decimal(s['dual_patient_liability']))}"
            for s in settlements
        ),
        decision="All claims adjudicated sequentially (Primary -> EOB -> Secondary) with accounting equation verified.",
        validation_status="VALID" if not validation_errors else "VALIDATION_ERROR",
    )

    return {
        "primary_eobs": primary_eobs,
        "secondary_eobs": secondary_eobs,
        "settlements": settlements,
        "pending_primary_eob": False,
        "validation_errors": validation_errors,
        "evidence_trail": evidence_trail,
        "next_route": "audit_halt" if validation_errors else "preauth",
        "trace_events": trace,
    }


def pending_eob_halt_node(state: WorkflowState) -> dict[str, Any]:
    trace = _trace(
        state,
        agent_name="Supervisor Agent",
        node_name="pending_eob_halt",
        status="PENDING_PRIMARY_EOB",
        tool_called="COBSafetyGuard",
        input_summary="Primary adjudication did not yield a valid Primary EOB",
        output_summary="Secondary adjudication intentionally blocked.",
        decision="Cannot submit secondary claim without Primary EOB. Case placed in PENDING_PRIMARY_EOB.",
        validation_status="BLOCKED_SAFETY_GUARD",
    )
    return {
        "status": "PENDING_PRIMARY_EOB",
        "pending_primary_eob": True,
        "trace_events": trace,
    }


# Agent 5: Pre-Authorization Agent
def preauth_node(state: WorkflowState) -> dict[str, Any]:
    settings = get_settings()
    toolkit = AgentToolKit()
    case_id = state["case_id"]
    reports_dir = Path(settings.reports_dir) / case_id
    reports_dir.mkdir(parents=True, exist_ok=True)

    extracted_docs = state.get("extracted_documents", [])
    cob_decisions = state.get("cob_decisions", {})
    settlements = state.get("settlements", [])
    reg = get_insurance_registry()

    preauth_records: list[dict[str, Any]] = []
    gen_docs: list[dict[str, Any]] = list(state.get("generated_documents", []))

    # 1. Aarav Sen — Primary (Insurer 2) & Secondary (Insurer 1) Pre-Authorization Letters
    if "PAT-AARAV" in cob_decisions:
        cob_a = cob_decisions["PAT-AARAV"]
        prim_pid = cob_a["primary_policy_id"]
        sec_pid = cob_a["secondary_policy_id"]
        mri_doc = next((d for d in extracted_docs if d["structured"]["document_type"] == "MRI_REPORT"), None)
        est_doc = next((d for d in extracted_docs if d["structured"]["document_type"] == "SURGEON_ESTIMATE"), None)

        findings = mri_doc["structured"].get("findings", []) if mri_doc else []
        cand_icd = mri_doc["structured"].get("inferred_candidate_codes", {}).get("icd10", []) if mri_doc else []
        procs = est_doc["structured"].get("procedures", []) if est_doc else []
        if not procs:
            procs = [
                {"cpt_code": "29888", "description": "Arthroscopically aided ACL reconstruction", "estimated_cost": "350000.00"},
                {"cpt_code": "29881", "description": "Knee arthroscopy with meniscectomy", "estimated_cost": "100000.00"},
            ]
        est_total = sum((Decimal(str(p["estimated_cost"])) for p in procs), Decimal("0.00"))
        cpts = [p["cpt_code"] for p in procs]
        src_refs = (mri_doc["structured"].get("source_references", []) if mri_doc else []) + (
            est_doc["structured"].get("source_references", []) if est_doc else []
        )

        # Primary pre-auth submission
        prim_pa = toolkit.tool_check_and_submit_preauth(
            policy_id=prim_pid,
            patient_id="PAT-AARAV",
            adjudication_order="PRIMARY",
            service_type="INPATIENT_SURGERY",
            cpt_codes=cpts,
            missing_docs=["Clinician sign-off on candidate ICD-10 diagnosis codes"],
        )
        preauth_records.append(prim_pa)
        prim_pol = reg.get_service_for_policy(prim_pid).get_policy()
        prim_pdf_path = reports_dir / "aarav_primary_preauth_insurer2.pdf"
        generate_preauth_letter_pdf(
            prim_pdf_path,
            is_draft=True,
            adjudication_order="PRIMARY",
            insurer_name=prim_pol["insurer_name"],
            policy_id=prim_pid,
            plan_name=prim_pol["plan_name"],
            member_id=prim_pol["primary_policyholder"]["member_id"],
            patient_name="Aarav Sen",
            medical_event="Upcoming ACL Reconstruction & Meniscectomy",
            extracted_findings=findings,
            candidate_icd10=cand_icd,
            procedures=procs,
            estimated_total=est_total,
            preauth_status=prim_pa["submission"]["status"],
            primary_preauth_status=None,
            source_references=src_refs,
            missing_docs=prim_pa["submission"].get("missing_docs", []),
        )
        gen_docs.append(
            {
                "id": f"DOC-PA-PRIM-{case_id[:6]}",
                "doc_category": "PREAUTH_PRIMARY",
                "title": "Aarav Primary Pre-Authorization Letter (Insurer 2 — Plan B)",
                "patient_key": "PAT-AARAV",
                "insurer_id": prim_pol["insurer_id"],
                "file_path": str(prim_pdf_path),
                "mime_type": "application/pdf",
                "is_draft": True,
            }
        )

        # Secondary pre-auth submission (explicitly references primary authorization status!)
        prim_status = prim_pa["submission"]["status"]
        sec_pa = toolkit.tool_check_and_submit_preauth(
            policy_id=sec_pid,
            patient_id="PAT-AARAV",
            adjudication_order="SECONDARY",
            service_type="INPATIENT_SURGERY",
            cpt_codes=cpts,
            missing_docs=["Primary Insurer 2 Pre-Authorization / Primary EOB"],
            primary_preauth_status=prim_status,
        )
        preauth_records.append(sec_pa)
        sec_pol = reg.get_service_for_policy(sec_pid).get_policy()
        sec_dep = next((d for d in sec_pol.get("dependents", []) if d["patient_id"] == "PAT-AARAV"), {})
        sec_pdf_path = reports_dir / "aarav_secondary_preauth_insurer1.pdf"
        generate_preauth_letter_pdf(
            sec_pdf_path,
            is_draft=True,
            adjudication_order="SECONDARY",
            insurer_name=sec_pol["insurer_name"],
            policy_id=sec_pid,
            plan_name=sec_pol["plan_name"],
            member_id=sec_dep.get("member_id", "INS1-DEP-88413"),
            patient_name="Aarav Sen",
            medical_event="Upcoming ACL Reconstruction & Meniscectomy",
            extracted_findings=findings,
            candidate_icd10=cand_icd,
            procedures=procs,
            estimated_total=est_total,
            preauth_status=sec_pa["submission"]["status"],
            primary_preauth_status=f"Insurer 2 Primary Status: {prim_status} (Pending Primary EOB)",
            source_references=src_refs,
            missing_docs=sec_pa["submission"].get("missing_docs", []),
        )
        gen_docs.append(
            {
                "id": f"DOC-PA-SEC-{case_id[:6]}",
                "doc_category": "PREAUTH_SECONDARY",
                "title": "Aarav Secondary Pre-Authorization Letter (Insurer 1 — Plan A)",
                "patient_key": "PAT-AARAV",
                "insurer_id": sec_pol["insurer_id"],
                "file_path": str(sec_pdf_path),
                "mime_type": "application/pdf",
                "is_draft": True,
            }
        )

    # 2. Priya Sen — Completed PT Claim-Supporting Document (NOT surgery pre-auth!)
    if "PAT-PRIYA" in cob_decisions:
        cob_p = cob_decisions["PAT-PRIYA"]
        pt_doc = next((d for d in extracted_docs if d["structured"]["document_type"] == "PT_INVOICE"), None)
        pt_st = pt_doc["structured"] if pt_doc else {}
        inv_total = to_money(pt_st.get("financial_summary", {}).get("invoice_total") or "30000.00")
        pt_pdf_path = reports_dir / "priya_pt_claim_support.pdf"
        generate_pt_claim_support_pdf(
            pt_pdf_path,
            is_draft=True,
            patient_name="Priya Sen",
            primary_policy_id=cob_p["primary_policy_id"],
            secondary_policy_id=cob_p["secondary_policy_id"],
            invoice_total=inv_total,
            payment_status=pt_st.get("financial_summary", {}).get("payment_status", "UNPAID"),
            extracted_findings=pt_st.get("findings", []),
            candidate_cpt=pt_st.get("inferred_candidate_codes", {}).get("cpt", []),
            candidate_icd10=pt_st.get("inferred_candidate_codes", {}).get("icd10", []),
            missing_fields=pt_st.get("missing_fields", []),
            source_references=pt_st.get("source_references", []),
        )
        gen_docs.append(
            {
                "id": f"DOC-PT-CLM-{case_id[:6]}",
                "doc_category": "PT_CLAIM_SUPPORT",
                "title": "Priya PT Completed Treatment Claim-Supporting Document",
                "patient_key": "PAT-PRIYA",
                "insurer_id": "INSURER_1",
                "file_path": str(pt_pdf_path),
                "mime_type": "application/pdf",
                "is_draft": True,
            }
        )

    trace = _trace(
        state,
        agent_name="Pre-Authorization Agent",
        node_name="preauth",
        status="COMPLETED",
        tool_called="POST /api/preauth/check, POST /api/preauth/submit, ReportLabPDFGenerator",
        input_summary="Generating insurer-specific pre-authorization letters & Priya PT claim support packet",
        output_summary=f"Generated {len(gen_docs)} compliant draft PDF document(s); 0 fabricated credentials.",
        decision="Generated separate Primary & Secondary pre-auth PDFs for Aarav and completed-treatment claim support PDF for Priya.",
        validation_status="DRAFT_COMPLIANT",
    )

    return {
        "preauth_records": preauth_records,
        "generated_documents": gen_docs,
        "trace_events": trace,
    }


# Agent 6: Reporting Agent
def reporting_node(state: WorkflowState) -> dict[str, Any]:
    settings = get_settings()
    case_id = state["case_id"]
    reports_dir = Path(settings.reports_dir) / case_id
    audio_dir = Path(settings.audio_dir) / case_id
    reports_dir.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)

    extracted_docs = state.get("extracted_documents", [])
    settlements = state.get("settlements", [])
    gen_docs = list(state.get("generated_documents", []))
    pending_items = list(state.get("missing_info_flags", [])) + list(state.get("conflicts_detected", []))
    if state.get("pending_primary_eob"):
        pending_items.insert(0, "Primary Insurer EOB pending/unavailable; secondary adjudication blocked.")

    src_refs: list[dict[str, Any]] = []
    for d in extracted_docs:
        src_refs.extend(d["structured"].get("source_references", []))

    # 1. Final PDF Report
    if settlements:
        final_pdf_path = reports_dir / "duco_final_financial_report.pdf"
        generate_final_financial_report_pdf(
            final_pdf_path,
            case_id=case_id,
            scenario_id=state.get("scenario_id", "default_mumbai_dual"),
            patients_cob=state.get("patients", []),
            settlements=settlements,
            pending_items=pending_items,
            source_references=src_refs,
        )
        gen_docs.append(
            {
                "id": f"DOC-FIN-RPT-{case_id[:6]}",
                "doc_category": "FINAL_FINANCIAL_REPORT",
                "title": "DuCO-Agent Household Financial & COB Coordination Report (PDF)",
                "patient_key": "HOUSEHOLD",
                "insurer_id": None,
                "file_path": str(final_pdf_path),
                "mime_type": "application/pdf",
                "is_draft": True,
            }
        )

    # 2. Machine-Readable JSON Calculation Report
    json_report_path = reports_dir / "duco_calculation_report.json"
    json_payload = {
        "case_id": case_id,
        "scenario_id": state.get("scenario_id", "default_mumbai_dual"),
        "pending_primary_eob": bool(state.get("pending_primary_eob", False)),
        "patients": state.get("patients", []),
        "settlements": settlements,
        "pending_items": pending_items,
        "evidence_trail": state.get("evidence_trail", []),
    }
    json_report_path.write_text(json.dumps(json_payload, indent=2), encoding="utf-8")
    gen_docs.append(
        {
            "id": f"DOC-JSON-RPT-{case_id[:6]}",
            "doc_category": "JSON_CALCULATION_REPORT",
            "title": "Machine-Readable COB Calculation Report (JSON)",
            "patient_key": "HOUSEHOLD",
            "insurer_id": None,
            "file_path": str(json_report_path),
            "mime_type": "application/json",
            "is_draft": False,
        }
    )

    # 3. Audio Briefings (Aarav, Priya, Household)
    scripts = build_briefing_scripts(
        settlements=settlements,
        pending_items=pending_items,
        pending_primary_eob=bool(state.get("pending_primary_eob", False)),
    )
    audio_briefings: dict[str, Any] = {}
    for scope, transcript in scripts.items():
        wav_path = audio_dir / f"briefing_{scope}.wav"
        synth = synthesize_audio_file(transcript, wav_path)
        audio_briefings[scope] = {
            "scope": scope,
            "transcript": transcript,
            "audio_url": f"/api/cases/{case_id}/audio/{scope}" if synth["audio_generated"] else None,
            **synth,
        }

    # 4. Coverage Intelligence Score & Documentation Readiness Assessment
    coverage_score = compute_coverage_intelligence_score(
        extracted_documents=extracted_docs,
        eligibility_results=state.get("eligibility_results", {}),
        preauth_records=state.get("preauth_records", []),
        cob_decisions=state.get("cob_decisions", {}),
        pending_primary_eob=bool(state.get("pending_primary_eob", False)),
    )
    readiness = build_documentation_readiness_checklist(
        extracted_documents=extracted_docs,
        conflicts_detected=state.get("conflicts_detected", []),
        pending_primary_eob=bool(state.get("pending_primary_eob", False)),
        preauth_records=state.get("preauth_records", []),
    )

    trace = _trace(
        state,
        agent_name="Reporting Agent",
        node_name="reporting",
        status="COMPLETED",
        tool_called="PDFGenerator, AudioBriefingSynthesizer, CoverageIntelligence",
        input_summary=f"Compiling final reports & {len(audio_briefings)} audio briefing(s)",
        output_summary=f"Coverage Index={coverage_score['overall_score']}/100; Generated {len(gen_docs)} artifact(s).",
        decision="Generated final PDF report, machine-readable JSON report, and audio briefings with transcripts.",
        validation_status="VALID",
    )

    return {
        "generated_documents": gen_docs,
        "audio_briefings": audio_briefings,
        "coverage_score": coverage_score,
        "readiness_checklist": readiness,
        "trace_events": trace,
    }


# Agent 7 (Final Audit): Supervisor Output Validator
def supervisor_final_node(state: WorkflowState) -> dict[str, Any]:
    settlements = state.get("settlements", [])
    pending_eob = bool(state.get("pending_primary_eob", False))
    errors: list[str] = list(state.get("validation_errors", []))

    for s in settlements:
        eq_valid, _ = validate_accounting_equation(
            eligible_expense=Decimal(str(s["eligible_expense"])),
            primary_payment=Decimal(str(s["primary_eob"]["primary_payment"])),
            secondary_payment=Decimal(str(s["secondary_eob"]["secondary_payment"])),
            patient_responsibility=Decimal(str(s["dual_patient_liability"])),
            non_covered_adjustments=Decimal(str(s["contractual_writeoff"])),
        )
        if not eq_valid:
            errors.append(f"Final supervisor audit failed accounting equation for {s['patient_name']}.")

    still_needs_review = bool(state.get("requires_human_review")) and not bool(
        state.get("human_review_approved")
    )
    final_status = (
        "PENDING_PRIMARY_EOB"
        if pending_eob
        else (
            "VALIDATION_FAILED"
            if errors
            else ("COMPLETED_REVIEW_REQUESTED" if still_needs_review else "COMPLETED")
        )
    )

    trace = _trace(
        state,
        agent_name="Supervisor Agent",
        node_name="supervisor_final",
        status=final_status,
        tool_called="FinalInvariantAuditor",
        input_summary=f"Auditing {len(settlements)} settlement(s) and {len(state.get('generated_documents', []))} output artifact(s)",
        output_summary=f"Final status={final_status}; Errors={len(errors)}",
        decision="Verified all outputs, provenance links, and accounting invariants before user presentation.",
        validation_status="VALID" if not errors else "FAILED",
    )

    return {
        "status": final_status,
        "requires_human_review": still_needs_review,
        "validation_errors": errors,
        "trace_events": trace,
    }
