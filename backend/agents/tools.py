from __future__ import annotations

from typing import Any
from backend.extraction.coding_lookup import VerifiedMedicalCodingLookup
from backend.insurers.service import get_insurance_registry


class AgentToolKit:
    """Explicit tool suite invoked by specialized LangGraph agents."""

    def __init__(self):
        self.coding = VerifiedMedicalCodingLookup()

    def tool_lookup_medical_codes(
        self, clinical_phrases: list[str], procedure_phrases: list[str]
    ) -> dict[str, Any]:
        icd10 = self.coding.lookup_icd10(clinical_phrases) if clinical_phrases else []
        cpt = self.coding.lookup_cpt(procedure_phrases) if procedure_phrases else []
        return {"icd10": icd10, "cpt": cpt}

    def tool_fetch_policy(self, policy_id: str) -> dict[str, Any]:
        reg = get_insurance_registry()
        return reg.get_service_for_policy(policy_id).get_policy()

    def tool_check_eligibility(
        self,
        policy_id: str,
        patient_id: str,
        patient_name: str,
        service_type: str,
        cpt_codes: list[str],
    ) -> dict[str, Any]:
        reg = get_insurance_registry()
        return reg.get_service_for_policy(policy_id).check_eligibility(
            patient_id=patient_id,
            patient_name=patient_name,
            service_type=service_type,
            cpt_codes=cpt_codes,
        )

    def tool_submit_primary_adjudication(
        self,
        policy_id: str,
        patient_id: str,
        service_type: str,
        lines: list[dict[str, Any]],
        claim_id: str | None = None,
    ) -> dict[str, Any]:
        reg = get_insurance_registry()
        svc = reg.get_service_for_policy(policy_id)
        claim = svc.submit_claim(
            {
                "claim_id": claim_id,
                "policy_id": policy_id,
                "patient_id": patient_id,
                "service_type": service_type,
                "lines": lines,
            }
        )
        return svc.primary_adjudication(
            {
                "claim_id": claim["claim_id"],
                "policy_id": policy_id,
                "patient_id": patient_id,
                "service_type": service_type,
                "lines": lines,
            }
        )

    def tool_submit_secondary_adjudication(
        self,
        policy_id: str,
        patient_id: str,
        service_type: str,
        lines: list[dict[str, Any]],
        primary_eob: dict[str, Any],
        claim_id: str | None = None,
    ) -> dict[str, Any]:
        reg = get_insurance_registry()
        svc = reg.get_service_for_policy(policy_id)
        return svc.secondary_adjudication(
            {
                "claim_id": claim_id,
                "policy_id": policy_id,
                "patient_id": patient_id,
                "service_type": service_type,
                "lines": lines,
                "primary_eob": primary_eob,
            }
        )

    def tool_check_and_submit_preauth(
        self,
        policy_id: str,
        patient_id: str,
        adjudication_order: str,
        service_type: str,
        cpt_codes: list[str],
        missing_docs: list[str],
        primary_preauth_status: str | None = None,
    ) -> dict[str, Any]:
        reg = get_insurance_registry()
        svc = reg.get_service_for_policy(policy_id)
        req_check = svc.check_preauth(
            {"service_type": service_type, "cpt_codes": cpt_codes}
        )
        submission = svc.submit_preauth(
            {
                "policy_id": policy_id,
                "patient_id": patient_id,
                "adjudication_order": adjudication_order,
                "service_type": service_type,
                "cpt_codes": cpt_codes,
                "missing_docs": missing_docs,
                "primary_preauth_status": primary_preauth_status,
            }
        )
        return {"requirement_check": req_check, "submission": submission}
