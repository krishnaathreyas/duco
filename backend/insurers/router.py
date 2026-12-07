from typing import Any, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.insurers.service import (
    InsurerServiceUnavailableError,
    get_insurance_registry,
)

router = APIRouter(prefix="/api", tags=["Mock Insurance APIs"])


class EligibilityRequest(BaseModel):
    policy_id: str
    patient_id: Optional[str] = None
    patient_name: Optional[str] = None
    service_type: str = "INPATIENT_SURGERY"
    cpt_codes: list[str] = Field(default_factory=list)


class ClaimLinePayload(BaseModel):
    cpt_code: str
    description: str
    billed_amount: str | float | int
    service_type: str = "INPATIENT_SURGERY"
    units: int = 1
    is_verified: bool = True


class ClaimSubmitRequest(BaseModel):
    claim_id: Optional[str] = None
    policy_id: str
    patient_id: str
    patient_name: str = ""
    service_type: str = "INPATIENT_SURGERY"
    lines: list[ClaimLinePayload]


class PrimaryAdjudicationRequest(BaseModel):
    claim_id: Optional[str] = None
    policy_id: str
    patient_id: str
    service_type: str = "INPATIENT_SURGERY"
    lines: list[ClaimLinePayload]


class SecondaryAdjudicationRequest(BaseModel):
    claim_id: Optional[str] = None
    policy_id: str
    patient_id: str
    service_type: str = "INPATIENT_SURGERY"
    lines: list[ClaimLinePayload]
    primary_eob: Optional[dict[str, Any]] = None


class PreauthCheckRequest(BaseModel):
    policy_id: str
    service_type: str = "INPATIENT_SURGERY"
    cpt_codes: list[str] = Field(default_factory=list)


class PreauthSubmitRequest(BaseModel):
    policy_id: str
    patient_id: str
    adjudication_order: str = "PRIMARY"
    service_type: str = "INPATIENT_SURGERY"
    cpt_codes: list[str] = Field(default_factory=list)
    missing_docs: list[str] = Field(default_factory=list)
    primary_preauth_status: Optional[str] = None


class PolicyConfigPatch(BaseModel):
    patch: dict[str, Any]
    simulate_outage: Optional[bool] = None


@router.get("/policies")
def list_policies() -> dict[str, Any]:
    reg = get_insurance_registry()
    policies = []
    for pid, svc in reg.services_by_policy.items():
        if svc.simulate_outage:
            policies.append({"policy_id": pid, "insurer_id": svc.insurer_id, "status": "UNAVAILABLE"})
        else:
            policies.append(svc.get_policy())
    return {
        "is_mock": True,
        "active_scenario_id": reg.active_scenario_id,
        "policies": policies,
    }


@router.get("/scenarios")
def list_scenarios() -> dict[str, Any]:
    reg = get_insurance_registry()
    return {
        "active_scenario_id": reg.active_scenario_id,
        "scenarios": reg.scenarios,
    }


@router.post("/scenarios/{scenario_id}/activate")
def activate_scenario(scenario_id: str) -> dict[str, Any]:
    reg = get_insurance_registry()
    try:
        scenario = reg.apply_scenario(scenario_id)
        return {"activated": True, "scenario": scenario}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/policies/{policy_id}")
def get_policy(policy_id: str) -> dict[str, Any]:
    reg = get_insurance_registry()
    try:
        svc = reg.get_service_for_policy(policy_id)
        return svc.get_policy()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except InsurerServiceUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.put("/policies/{policy_id}/config")
def update_policy_config(policy_id: str, body: PolicyConfigPatch) -> dict[str, Any]:
    reg = get_insurance_registry()
    try:
        svc = reg.get_service_for_policy(policy_id)
        if body.simulate_outage is not None:
            svc.simulate_outage = body.simulate_outage
        if body.patch:
            svc.update_config(body.patch)
        return {"updated": True, "policy_id": policy_id, "simulate_outage": svc.simulate_outage}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/eligibility/check")
def check_eligibility(req: EligibilityRequest) -> dict[str, Any]:
    reg = get_insurance_registry()
    try:
        svc = reg.get_service_for_policy(req.policy_id)
        return svc.check_eligibility(
            patient_id=req.patient_id,
            patient_name=req.patient_name,
            service_type=req.service_type,
            cpt_codes=req.cpt_codes,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except InsurerServiceUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.post("/claims/submit")
def submit_claim(req: ClaimSubmitRequest) -> dict[str, Any]:
    reg = get_insurance_registry()
    try:
        svc = reg.get_service_for_policy(req.policy_id)
        return svc.submit_claim(req.model_dump())
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except InsurerServiceUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.post("/claims/primary-adjudication")
def primary_adjudication(req: PrimaryAdjudicationRequest) -> dict[str, Any]:
    reg = get_insurance_registry()
    try:
        svc = reg.get_service_for_policy(req.policy_id)
        return svc.primary_adjudication(req.model_dump())
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except InsurerServiceUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.post("/claims/secondary-adjudication")
def secondary_adjudication(req: SecondaryAdjudicationRequest) -> dict[str, Any]:
    reg = get_insurance_registry()
    try:
        svc = reg.get_service_for_policy(req.policy_id)
        return svc.secondary_adjudication(req.model_dump())
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except InsurerServiceUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.post("/preauth/check")
def preauth_check(req: PreauthCheckRequest) -> dict[str, Any]:
    reg = get_insurance_registry()
    try:
        svc = reg.get_service_for_policy(req.policy_id)
        return svc.check_preauth(req.model_dump())
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except InsurerServiceUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.post("/preauth/submit")
def preauth_submit(req: PreauthSubmitRequest) -> dict[str, Any]:
    reg = get_insurance_registry()
    try:
        svc = reg.get_service_for_policy(req.policy_id)
        return svc.submit_preauth(req.model_dump())
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except InsurerServiceUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.get("/claims/{claim_id}/status")
def get_claim_status(claim_id: str) -> dict[str, Any]:
    reg = get_insurance_registry()
    try:
        _, claim = reg.find_claim_across_insurers(claim_id)
    except InsurerServiceUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    if not claim:
        raise HTTPException(status_code=404, detail=f"Claim {claim_id} not found")
    return claim


@router.get("/claims/{claim_id}/eob")
def get_claim_eob(claim_id: str) -> dict[str, Any]:
    reg = get_insurance_registry()
    try:
        eobs = reg.find_eobs_across_insurers(claim_id)
    except InsurerServiceUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    if not eobs:
        raise HTTPException(status_code=404, detail=f"No EOB found for claim {claim_id}")
    return {"claim_id": claim_id, "eobs": eobs}
