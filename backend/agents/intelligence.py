from __future__ import annotations

from typing import Any


def compute_coverage_intelligence_score(
    *,
    extracted_documents: list[dict[str, Any]],
    eligibility_results: dict[str, Any],
    preauth_records: list[dict[str, Any]],
    cob_decisions: dict[str, Any],
    pending_primary_eob: bool,
) -> dict[str, Any]:
    """
    Transparent 0-100 Coverage & Documentation Completeness Score.
    Explicitly NOT a probability of claim approval.
    """
    doc_types = {d["structured"]["document_type"] for d in extracted_documents}
    expected = {"MRI_REPORT", "SURGEON_ESTIMATE", "PT_INVOICE", "USER_QUERY"}
    doc_avail = round((len(doc_types & expected) / len(expected)) * 100)

    confs = [float(d["structured"].get("confidence", 0.0)) for d in extracted_documents]
    extraction_conf = round((sum(confs) / len(confs)) * 100) if confs else 0

    missing_count = sum(len(d["structured"].get("missing_fields", [])) for d in extracted_documents)
    clinical_completeness = max(35, 100 - (missing_count * 12))

    elig_ok = any(
        isinstance(pol_res, dict) and pol_res.get("eligible")
        for patient_res in eligibility_results.values()
        if isinstance(patient_res, dict)
        for pol_res in patient_res.values()
    )
    elig_score = 100 if elig_ok and not pending_primary_eob else (50 if elig_ok else 0)

    auth_submitted = any(r.get("submission", {}).get("preauth_id") for r in preauth_records)
    auth_score = 75 if auth_submitted else 25

    policy_score = 100 if len(cob_decisions) >= 2 else (50 if len(cob_decisions) == 1 else 0)

    components = [
        {"key": "document_availability", "label": "Document Availability", "score": doc_avail, "weight": 0.20},
        {"key": "extraction_confidence", "label": "Data Extraction Confidence", "score": extraction_conf, "weight": 0.20},
        {"key": "clinical_evidence_completeness", "label": "Clinical Evidence & Coding Completeness", "score": clinical_completeness, "weight": 0.20},
        {"key": "eligibility_verification", "label": "Eligibility & Primary EOB Status", "score": elig_score, "weight": 0.15},
        {"key": "authorization_status", "label": "Pre-Authorization Readiness", "score": auth_score, "weight": 0.15},
        {"key": "policy_rule_availability", "label": "Policy Rule Availability", "score": policy_score, "weight": 0.10},
    ]

    overall = round(sum(c["score"] * c["weight"] for c in components))
    return {
        "overall_score": overall,
        "label": "Coverage & Documentation Completeness Index",
        "disclaimer": "Measures documentation and rule completeness only; NOT a probability or guarantee of claim approval.",
        "components": components,
    }


def build_documentation_readiness_checklist(
    *,
    extracted_documents: list[dict[str, Any]],
    conflicts_detected: list[str],
    pending_primary_eob: bool,
    preauth_records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Documentation Readiness Assessment (not a guaranteed rejection predictor).
    Flags missing clinical notes, missing primary EOB, unverified codes, missing pre-auth,
    and inconsistent patient details.
    """
    checklist: list[dict[str, Any]] = []

    if pending_primary_eob:
        checklist.append(
            {
                "id": "missing_primary_eob",
                "severity": "HIGH",
                "title": "Missing Primary EOB",
                "status": "ACTION_REQUIRED",
                "detail": "Primary insurer adjudication failed or EOB is missing; secondary adjudication is blocked.",
            }
        )
    else:
        checklist.append(
            {
                "id": "primary_eob_available",
                "severity": "OK",
                "title": "Primary EOB Available",
                "status": "READY",
                "detail": "Primary insurer EOB successfully generated and consumed by secondary adjudication.",
            }
        )

    unverified_items = []
    missing_notes = []
    for doc in extracted_documents:
        st = doc["structured"]
        inferred = st.get("inferred_candidate_codes", {})
        if inferred.get("icd10") or inferred.get("cpt"):
            unverified_items.append(st.get("document_type"))
        for mf in st.get("missing_fields", []):
            missing_notes.append(f"{st.get('document_type')}: {mf}")

    if unverified_items:
        checklist.append(
            {
                "id": "unverified_codes",
                "severity": "MEDIUM",
                "title": "Unverified Candidate Procedure / Diagnosis Codes",
                "status": "REVIEW_NEEDED",
                "detail": f"Candidate codes inferred from clinical notes in {', '.join(unverified_items)} require clinician verification.",
            }
        )

    if missing_notes:
        checklist.append(
            {
                "id": "missing_clinical_details",
                "severity": "MEDIUM",
                "title": "Missing Clinical / Billing Documentation Fields",
                "status": "REVIEW_NEEDED",
                "detail": "; ".join(missing_notes[:4]),
            }
        )

    if conflicts_detected:
        checklist.append(
            {
                "id": "inconsistent_patient_details",
                "severity": "HIGH",
                "title": "Inconsistent Patient or Financial Details",
                "status": "ACTION_REQUIRED",
                "detail": "; ".join(conflicts_detected),
            }
        )

    pending_auths = [
        r for r in preauth_records
        if r.get("submission", {}).get("status") in ("PENDING_DOCUMENTATION", "PENDING_PRIMARY_AUTHORIZATION", "SUBMITTED_PENDING_REVIEW")
    ]
    if pending_auths:
        checklist.append(
            {
                "id": "pending_policy_authorization",
                "severity": "MEDIUM",
                "title": "Pre-Authorization Drafts Pending Insurer Decision",
                "status": "PENDING_INSURER",
                "detail": f"{len(pending_auths)} pre-authorization packet(s) prepared as drafts; formal insurer authorization is still pending.",
            }
        )

    return checklist
