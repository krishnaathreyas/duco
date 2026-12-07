from decimal import Decimal
from typing import Literal, Optional
from pydantic import BaseModel, Field


class ProcedureLineInput(BaseModel):
    cpt_code: str
    description: str
    billed_amount: Decimal
    service_type: Literal["INPATIENT_SURGERY", "OUTPATIENT_PT"] = "INPATIENT_SURGERY"
    units: int = 1
    is_verified: bool = True


class PolicyFinancialProfile(BaseModel):
    policy_id: str
    insurer_id: str
    insurer_name: str
    plan_name: str
    network_status: str = "IN_NETWORK"
    annual_deductible: Decimal
    deductible_satisfied_ytd: Decimal = Decimal("0.00")
    coinsurance_insurer_share: Decimal = Decimal("0.80")
    coinsurance_patient_share: Decimal = Decimal("0.20")
    copayment_amount: Decimal = Decimal("0.00")
    annual_maximum: Decimal
    benefit_used_ytd: Decimal = Decimal("0.00")
    deductible_rollover_rule: Literal[
        "no_credit", "full_credit", "partial_credit", "plan_specific"
    ] = "no_credit"
    deductible_credit_ratio: Decimal = Decimal("0.00")
    secondary_cob_method: Literal[
        "standard_cob", "carve_out", "remaining_cost_sharing"
    ] = "standard_cob"
    max_combined_payment_rule: str = "up_to_allowed_expense"
    procedure_coverage: dict[str, dict] = Field(default_factory=dict)


class PrimaryEOBResult(BaseModel):
    eob_id: str
    policy_id: str
    insurer_id: str
    billed_amount: Decimal
    allowed_amount: Decimal
    excluded_amount: Decimal
    contractual_writeoff: Decimal
    deductible_applied: Decimal
    copayment_applied: Decimal
    coinsurance_applied: Decimal
    primary_payment: Decimal
    patient_responsibility: Decimal
    remaining_annual_benefit: Decimal
    updated_deductible_satisfied_ytd: Decimal
    adjustment_reasons: list[str]
    line_breakdowns: list[dict]


class SecondaryEOBResult(BaseModel):
    eob_id: str
    policy_id: str
    insurer_id: str
    primary_eob_id: str
    billed_amount: Decimal
    allowed_amount: Decimal
    excluded_amount: Decimal
    contractual_writeoff: Decimal
    deductible_credit_applied: Decimal
    deductible_applied: Decimal
    copayment_applied: Decimal
    coinsurance_applied: Decimal
    secondary_payment: Decimal
    patient_responsibility: Decimal
    remaining_annual_benefit: Decimal
    updated_deductible_satisfied_ytd: Decimal
    cob_cap_applied: Decimal
    adjustment_reasons: list[str]


class LineExplainability(BaseModel):
    item_key: str
    label: str
    amount: Decimal
    formula: str
    plain_language_explanation: str
    source_policy_id: Optional[str] = None


class ScenarioComparisonOutcome(BaseModel):
    scenario_label: str
    rollover_rule: str
    cob_method: str
    primary_payment: Decimal
    secondary_payment: Decimal
    patient_responsibility: Decimal
    savings_vs_baseline: Decimal
    permissible: bool
    note: str


class CoordinatedSettlementResult(BaseModel):
    patient_key: str
    patient_name: str
    medical_event: str
    primary_policy_id: str
    secondary_policy_id: str
    billed_amount: Decimal
    eligible_expense: Decimal
    contractual_writeoff: Decimal
    excluded_amount: Decimal
    primary_eob: PrimaryEOBResult
    secondary_eob: SecondaryEOBResult
    baseline_patient_liability: Decimal
    dual_patient_liability: Decimal
    patient_savings: Decimal
    savings_explanation: str
    accounting_equation_valid: bool
    accounting_equation_check: dict[str, Decimal]
    alternative_scenarios: list[ScenarioComparisonOutcome]
    explain_my_bill: list[LineExplainability]
