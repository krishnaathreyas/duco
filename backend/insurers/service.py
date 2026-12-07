from __future__ import annotations

import copy
from decimal import Decimal
import json
from pathlib import Path
from typing import Any, Optional
import uuid

from backend.config.settings import get_settings
from backend.financial.engine import (
    adjudicate_primary_claim,
    adjudicate_secondary_claim,
    to_money,
)
from backend.financial.models import (
    PolicyFinancialProfile,
    PrimaryEOBResult,
    ProcedureLineInput,
    SecondaryEOBResult,
)


class InsurerServiceUnavailableError(RuntimeError):
    """Raised when a simulated insurer endpoint is experiencing an outage."""


class MockInsurerService:
    """
    Independent simulated insurer backend service for a single insurer (Insurer 1 or Insurer 2).
    Loads policy rules from configurable JSON without hardcoded outcomes and persists EOB/claim state.
    """

    def __init__(self, insurer_id: str, policy_config: dict[str, Any]):
        self.insurer_id = insurer_id
        self.base_policy_config = copy.deepcopy(policy_config)
        self.policy_config = copy.deepcopy(policy_config)
        self.claims: dict[str, dict[str, Any]] = {}
        self.eobs: dict[str, list[dict[str, Any]]] = {}
        self.preauths: dict[str, dict[str, Any]] = {}
        self.simulate_outage: bool = False

    def reset_policy(self) -> None:
        self.policy_config = copy.deepcopy(self.base_policy_config)
        self.simulate_outage = False

    def update_config(self, patch: dict[str, Any]) -> dict[str, Any]:
        self._deep_merge(self.policy_config, patch)
        return self.get_policy()

    def _deep_merge(self, target: dict[str, Any], patch: dict[str, Any]) -> None:
        for key, value in patch.items():
            if isinstance(value, dict) and isinstance(target.get(key), dict):
                self._deep_merge(target[key], value)
            else:
                target[key] = copy.deepcopy(value)

    def _check_health(self) -> None:
        if self.simulate_outage:
            raise InsurerServiceUnavailableError(
                f"Simulated outage on {self.insurer_id} API endpoint."
            )

    def get_policy(self) -> dict[str, Any]:
        self._check_health()
        data = copy.deepcopy(self.policy_config)
        data["is_mock"] = True
        data["mock_notice"] = (
            "Illustrative simulated insurer policy record. Not an actual insurance contract."
        )
        return data

    def _find_member_role(self, patient_id: str | None, patient_name: str | None) -> tuple[str | None, dict | None]:
        primary = self.policy_config.get("primary_policyholder", {})
        if (patient_id and primary.get("patient_id") == patient_id) or (
            patient_name and primary.get("name", "").lower() == patient_name.lower()
        ):
            return "PRIMARY_POLICYHOLDER", primary
        for dep in self.policy_config.get("dependents", []):
            if (patient_id and dep.get("patient_id") == patient_id) or (
                patient_name and dep.get("name", "").lower() == patient_name.lower()
            ):
                return "DEPENDENT", dep
        return None, None

    def check_eligibility(
        self,
        patient_id: str | None = None,
        patient_name: str | None = None,
        service_type: str = "INPATIENT_SURGERY",
        cpt_codes: list[str] | None = None,
    ) -> dict[str, Any]:
        self._check_health()
        role, member = self._find_member_role(patient_id, patient_name)
        if not role or not member:
            return {
                "is_mock": True,
                "insurer_id": self.insurer_id,
                "policy_id": self.policy_config["policy_id"],
                "eligible": False,
                "member_role": None,
                "reason": "Patient is not enrolled as primary policyholder or dependent under this policy.",
            }

        pid = member["patient_id"]
        ded_total = Decimal(str(self.policy_config["annual_deductible"]))
        ded_ytd = Decimal(str(self.policy_config.get("deductible_satisfied_ytd", {}).get(pid, "0.00")))
        ann_max = Decimal(str(self.policy_config["annual_maximum"]))
        used_ytd = Decimal(str(self.policy_config.get("benefit_used_ytd", {}).get(pid, "0.00")))

        proc_status = {}
        for code in cpt_codes or []:
            cov = self.policy_config.get("procedure_coverage", {}).get(
                code, {"covered": True, "allowed_ratio": "1.00", "requires_preauth": False}
            )
            proc_status[code] = cov

        return {
            "is_mock": True,
            "insurer_id": self.insurer_id,
            "insurer_name": self.policy_config["insurer_name"],
            "policy_id": self.policy_config["policy_id"],
            "plan_name": self.policy_config["plan_name"],
            "eligible": True,
            "patient_id": pid,
            "patient_name": member["name"],
            "member_id": member["member_id"],
            "member_role": role,
            "network_status": self.policy_config.get("network_status", "IN_NETWORK"),
            "annual_deductible": str(to_money(ded_total)),
            "deductible_satisfied_ytd": str(to_money(ded_ytd)),
            "remaining_deductible": str(to_money(max(Decimal("0.00"), ded_total - ded_ytd))),
            "annual_maximum": str(to_money(ann_max)),
            "benefit_used_ytd": str(to_money(used_ytd)),
            "remaining_annual_benefit": str(to_money(max(Decimal("0.00"), ann_max - used_ytd))),
            "coordination_rules": self.policy_config.get("coordination_rules", {}),
            "authorization_rules": self.policy_config.get("authorization_rules", {}),
            "procedure_status": proc_status,
            "exclusions": self.policy_config.get("exclusions", []),
        }

    def build_financial_profile(
        self,
        patient_id: str,
        service_type: str = "INPATIENT_SURGERY",
    ) -> PolicyFinancialProfile:
        cfg = self.policy_config
        ded_ytd = Decimal(str(cfg.get("deductible_satisfied_ytd", {}).get(patient_id, "0.00")))
        used_ytd = Decimal(str(cfg.get("benefit_used_ytd", {}).get(patient_id, "0.00")))
        copay = Decimal(str(cfg.get("copayments", {}).get(service_type, "0.00")))
        cob = cfg.get("coordination_rules", {})
        return PolicyFinancialProfile(
            policy_id=cfg["policy_id"],
            insurer_id=cfg["insurer_id"],
            insurer_name=cfg["insurer_name"],
            plan_name=cfg["plan_name"],
            network_status=cfg.get("network_status", "IN_NETWORK"),
            annual_deductible=Decimal(str(cfg["annual_deductible"])),
            deductible_satisfied_ytd=ded_ytd,
            coinsurance_insurer_share=Decimal(str(cfg["coinsurance_insurer_share"])),
            coinsurance_patient_share=Decimal(str(cfg["coinsurance_patient_share"])),
            copayment_amount=copay,
            annual_maximum=Decimal(str(cfg["annual_maximum"])),
            benefit_used_ytd=used_ytd,
            deductible_rollover_rule=cob.get("deductible_rollover_rule", "no_credit"),
            deductible_credit_ratio=Decimal(str(cob.get("deductible_credit_ratio", "0.00"))),
            secondary_cob_method=cob.get("secondary_cob_method", "standard_cob"),
            max_combined_payment_rule=cob.get("max_combined_payment_rule", "up_to_allowed_expense"),
            procedure_coverage=cfg.get("procedure_coverage", {}),
        )

    def submit_claim(self, claim_payload: dict[str, Any]) -> dict[str, Any]:
        self._check_health()
        claim_id = claim_payload.get("claim_id") or f"CLM-{self.insurer_id}-{uuid.uuid4().hex[:8].upper()}"
        record = {
            "is_mock": True,
            "claim_id": claim_id,
            "insurer_id": self.insurer_id,
            "policy_id": self.policy_config["policy_id"],
            "patient_id": claim_payload["patient_id"],
            "patient_name": claim_payload.get("patient_name", ""),
            "service_type": claim_payload.get("service_type", "INPATIENT_SURGERY"),
            "lines": claim_payload.get("lines", []),
            "status": "SUBMITTED",
        }
        self.claims[claim_id] = record
        return record

    def primary_adjudication(self, payload: dict[str, Any]) -> dict[str, Any]:
        self._check_health()
        claim_id = payload.get("claim_id") or f"CLM-{self.insurer_id}-{uuid.uuid4().hex[:8].upper()}"
        patient_id = payload["patient_id"]
        service_type = payload.get("service_type", "INPATIENT_SURGERY")
        lines = [ProcedureLineInput(**item) for item in payload["lines"]]

        profile = self.build_financial_profile(patient_id, service_type=service_type)
        eob = adjudicate_primary_claim(lines, profile)
        eob_dict = json.loads(eob.model_dump_json())
        eob_dict["is_mock"] = True
        eob_dict["claim_id"] = claim_id
        eob_dict["adjudication_order"] = "PRIMARY"

        if claim_id in self.claims:
            self.claims[claim_id]["status"] = "PRIMARY_ADJUDICATED"
        else:
            self.claims[claim_id] = {
                "is_mock": True,
                "claim_id": claim_id,
                "insurer_id": self.insurer_id,
                "policy_id": self.policy_config["policy_id"],
                "patient_id": patient_id,
                "service_type": service_type,
                "lines": payload["lines"],
                "status": "PRIMARY_ADJUDICATED",
            }
        self.eobs.setdefault(claim_id, []).append(eob_dict)
        return eob_dict

    def secondary_adjudication(self, payload: dict[str, Any]) -> dict[str, Any]:
        self._check_health()
        primary_eob_data = payload.get("primary_eob")
        if not primary_eob_data:
            raise ValueError(
                "Primary EOB is mandatory before secondary adjudication can be executed."
            )
        primary_eob = PrimaryEOBResult(**primary_eob_data)
        claim_id = payload.get("claim_id") or primary_eob_data.get("claim_id") or f"CLM-{self.insurer_id}-{uuid.uuid4().hex[:8].upper()}"
        patient_id = payload["patient_id"]
        service_type = payload.get("service_type", "INPATIENT_SURGERY")
        lines = [ProcedureLineInput(**item) for item in payload["lines"]]

        profile = self.build_financial_profile(patient_id, service_type=service_type)
        eob: SecondaryEOBResult = adjudicate_secondary_claim(lines, profile, primary_eob)
        eob_dict = json.loads(eob.model_dump_json())
        eob_dict["is_mock"] = True
        eob_dict["claim_id"] = claim_id
        eob_dict["adjudication_order"] = "SECONDARY"

        self.claims[claim_id] = {
            "is_mock": True,
            "claim_id": claim_id,
            "insurer_id": self.insurer_id,
            "policy_id": self.policy_config["policy_id"],
            "patient_id": patient_id,
            "service_type": service_type,
            "lines": payload["lines"],
            "status": "SECONDARY_ADJUDICATED",
        }
        self.eobs.setdefault(claim_id, []).append(eob_dict)
        return eob_dict

    def check_preauth(self, payload: dict[str, Any]) -> dict[str, Any]:
        self._check_health()
        service_type = payload.get("service_type", "INPATIENT_SURGERY")
        cpt_codes = payload.get("cpt_codes", [])
        auth_rules = self.policy_config.get("authorization_rules", {})
        proc_cov = self.policy_config.get("procedure_coverage", {})

        required_codes = []
        for code in cpt_codes:
            if proc_cov.get(code, {}).get("requires_preauth", False):
                required_codes.append(code)

        if service_type == "INPATIENT_SURGERY":
            requires_preauth = bool(auth_rules.get("requires_preauth_for_surgery", True)) or bool(required_codes)
        else:
            requires_preauth = bool(auth_rules.get("requires_preauth_for_outpatient_pt", False))

        return {
            "is_mock": True,
            "insurer_id": self.insurer_id,
            "policy_id": self.policy_config["policy_id"],
            "service_type": service_type,
            "preauth_required": requires_preauth,
            "codes_requiring_preauth": required_codes,
            "pt_requires_cpt_verification": bool(auth_rules.get("pt_requires_cpt_verification", True)),
            "required_supporting_docs": (
                ["MRI Diagnostic Report", "Surgeon Cost Estimate with CPT codes", "Clinical Necessity Summary"]
                if service_type == "INPATIENT_SURGERY"
                else ["Itemized Clinic Invoice", "Verified CPT/ICD-10 Codes", "Treating Therapist Session Notes"]
            ),
        }

    def submit_preauth(self, payload: dict[str, Any]) -> dict[str, Any]:
        self._check_health()
        preauth_id = f"PA-{self.insurer_id}-{uuid.uuid4().hex[:8].upper()}"
        missing_docs = payload.get("missing_docs", [])
        primary_status = payload.get("primary_preauth_status")
        order = payload.get("adjudication_order", "PRIMARY")

        if missing_docs:
            status = "PENDING_DOCUMENTATION"
        elif order == "SECONDARY" and primary_status in (None, "PENDING_DOCUMENTATION", "PENDING_PRIMARY_EOB"):
            status = "PENDING_PRIMARY_AUTHORIZATION"
        else:
            status = "SUBMITTED_PENDING_REVIEW"

        record = {
            "is_mock": True,
            "preauth_id": preauth_id,
            "insurer_id": self.insurer_id,
            "policy_id": self.policy_config["policy_id"],
            "patient_id": payload["patient_id"],
            "adjudication_order": order,
            "status": status,
            "missing_docs": missing_docs,
            "primary_preauth_status": primary_status,
            "note": "Simulated mock insurer pre-authorization intake response. Not an actual approval.",
        }
        self.preauths[preauth_id] = record
        return record

    def get_claim_status(self, claim_id: str) -> dict[str, Any] | None:
        self._check_health()
        return self.claims.get(claim_id)

    def get_claim_eobs(self, claim_id: str) -> list[dict[str, Any]]:
        self._check_health()
        return self.eobs.get(claim_id, [])


class MockInsuranceRegistry:
    """Registry managing two independent simulated insurer services (Insurer 1 & Insurer 2)."""

    def __init__(self, config_path: str | None = None):
        settings = get_settings()
        self.config_path = Path(config_path or settings.mock_policy_config_path)
        with self.config_path.open("r", encoding="utf-8") as f:
            self.raw_config = json.load(f)

        policies = self.raw_config["policies"]
        self.insurer_1 = MockInsurerService("INSURER_1", policies["PLAN-A-INS1"])
        self.insurer_2 = MockInsurerService("INSURER_2", policies["PLAN-B-INS2"])
        self.services_by_policy = {
            "PLAN-A-INS1": self.insurer_1,
            "PLAN-B-INS2": self.insurer_2,
        }
        self.services_by_insurer = {
            "INSURER_1": self.insurer_1,
            "INSURER_2": self.insurer_2,
        }
        self.scenarios = self.raw_config.get("scenarios", [])
        self.active_scenario_id = self.raw_config.get("default_scenario", "default_mumbai_dual")

    def get_service_for_policy(self, policy_id: str) -> MockInsurerService:
        svc = self.services_by_policy.get(policy_id)
        if not svc:
            raise KeyError(f"Unknown policy_id: {policy_id}")
        return svc

    def get_service_for_insurer(self, insurer_id: str) -> MockInsurerService:
        svc = self.services_by_insurer.get(insurer_id)
        if not svc:
            raise KeyError(f"Unknown insurer_id: {insurer_id}")
        return svc

    def find_claim_across_insurers(self, claim_id: str) -> tuple[MockInsurerService | None, dict[str, Any] | None]:
        for svc in (self.insurer_1, self.insurer_2):
            claim = svc.get_claim_status(claim_id)
            if claim:
                return svc, claim
        return None, None

    def find_eobs_across_insurers(self, claim_id: str) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for svc in (self.insurer_1, self.insurer_2):
            results.extend(svc.get_claim_eobs(claim_id))
        return results

    def apply_scenario(self, scenario_id: str) -> dict[str, Any]:
        self.insurer_1.reset_policy()
        self.insurer_2.reset_policy()
        scenario = next((s for s in self.scenarios if s["scenario_id"] == scenario_id), None)
        if not scenario:
            raise KeyError(f"Unknown scenario_id: {scenario_id}")
        self.active_scenario_id = scenario_id
        overrides = scenario.get("overrides", {})
        if "PLAN-A-INS1" in overrides:
            self.insurer_1.update_config(overrides["PLAN-A-INS1"])
        if "PLAN-B-INS2" in overrides:
            self.insurer_2.update_config(overrides["PLAN-B-INS2"])
        if overrides.get("simulate_primary_failure"):
            self.insurer_2.simulate_outage = True
        return scenario


_registry_singleton: Optional[MockInsuranceRegistry] = None


def get_insurance_registry() -> MockInsuranceRegistry:
    global _registry_singleton
    if _registry_singleton is None:
        _registry_singleton = MockInsuranceRegistry()
    return _registry_singleton


def reset_insurance_registry(config_path: str | None = None) -> MockInsuranceRegistry:
    global _registry_singleton
    _registry_singleton = MockInsuranceRegistry(config_path=config_path)
    return _registry_singleton
