from decimal import Decimal
import pytest

from backend.financial.engine import (
    accumulate_deductible,
    adjudicate_primary_claim,
    adjudicate_secondary_claim,
    apply_deductible,
    calculate_coinsurance,
    calculate_copayment,
    calculate_eligible_expenses,
    calculate_patient_liability,
    calculate_remaining_annual_benefit,
    enforce_cob_limit,
    format_inr,
    run_coordinated_settlement,
    validate_accounting_equation,
)
from backend.financial.models import PolicyFinancialProfile, ProcedureLineInput


def _make_policy(**overrides) -> PolicyFinancialProfile:
    base = dict(
        policy_id="POL-TEST",
        insurer_id="INS_TEST",
        insurer_name="Test Insurer",
        plan_name="Test Plan",
        annual_deductible=Decimal("25000.00"),
        deductible_satisfied_ytd=Decimal("0.00"),
        coinsurance_insurer_share=Decimal("0.80"),
        coinsurance_patient_share=Decimal("0.20"),
        copayment_amount=Decimal("0.00"),
        annual_maximum=Decimal("500000.00"),
        benefit_used_ytd=Decimal("0.00"),
        deductible_rollover_rule="no_credit",
        deductible_credit_ratio=Decimal("0.00"),
        secondary_cob_method="standard_cob",
        procedure_coverage={},
    )
    base.update(overrides)
    return PolicyFinancialProfile(**base)


def _surgery_lines() -> list[ProcedureLineInput]:
    return [
        ProcedureLineInput(
            cpt_code="29888",
            description="ACL reconstruction",
            billed_amount=Decimal("350000.00"),
        ),
        ProcedureLineInput(
            cpt_code="29881",
            description="Meniscectomy",
            billed_amount=Decimal("100000.00"),
        ),
    ]


def test_zero_deductible():
    pol = _make_policy(annual_deductible=Decimal("0.00"))
    eob = adjudicate_primary_claim(_surgery_lines(), pol)
    assert eob.deductible_applied == Decimal("0.00")
    assert eob.primary_payment == Decimal("360000.00")
    assert eob.patient_responsibility == Decimal("90000.00")


def test_partially_satisfied_deductible():
    pol = _make_policy(annual_deductible=Decimal("25000.00"), deductible_satisfied_ytd=Decimal("5000.00"))
    eob = adjudicate_primary_claim(_surgery_lines(), pol)
    assert eob.deductible_applied == Decimal("20000.00")
    # 80% of (450000 - 20000) = 344000
    assert eob.primary_payment == Decimal("344000.00")
    assert eob.patient_responsibility == Decimal("106000.00")


def test_fully_satisfied_deductible():
    pol = _make_policy(annual_deductible=Decimal("25000.00"), deductible_satisfied_ytd=Decimal("25000.00"))
    eob = adjudicate_primary_claim(_surgery_lines(), pol)
    assert eob.deductible_applied == Decimal("0.00")
    assert eob.primary_payment == Decimal("360000.00")


def test_maximum_benefit_reached():
    pol = _make_policy(
        annual_deductible=Decimal("25000.00"),
        deductible_satisfied_ytd=Decimal("5000.00"),
        annual_maximum=Decimal("300000.00"),
    )
    eob = adjudicate_primary_claim(_surgery_lines(), pol)
    assert eob.primary_payment == Decimal("300000.00")
    assert eob.remaining_annual_benefit == Decimal("0.00")
    assert eob.patient_responsibility == Decimal("150000.00")


def test_non_covered_procedure():
    pol = _make_policy(
        procedure_coverage={
            "29888": {"covered": True, "allowed_ratio": "1.00"},
            "29881": {"covered": False, "allowed_ratio": "0.00"},
        }
    )
    eob = adjudicate_primary_claim(_surgery_lines(), pol)
    assert eob.allowed_amount == Decimal("350000.00")
    assert eob.excluded_amount == Decimal("100000.00")
    # 80% of (350000 - 25000) = 260000; patient pays 90000 + 100000 excluded = 190000
    assert eob.primary_payment == Decimal("260000.00")
    assert eob.patient_responsibility == Decimal("190000.00")


def test_secondary_insurer_pays_nothing():
    prim = _make_policy(policy_id="P1", annual_deductible=Decimal("0.00"), coinsurance_insurer_share=Decimal("0.90"), coinsurance_patient_share=Decimal("0.10"))
    sec = _make_policy(policy_id="S1", annual_deductible=Decimal("0.00"), coinsurance_insurer_share=Decimal("0.70"), coinsurance_patient_share=Decimal("0.30"), secondary_cob_method="carve_out")
    res = run_coordinated_settlement("PAT-1", "Test", "Surgery", _surgery_lines(), prim, sec)
    assert res.secondary_eob.secondary_payment == Decimal("0.00")
    assert res.accounting_equation_valid is True


def test_secondary_insurer_covers_remaining_eligible_cost():
    prim = _make_policy(policy_id="P1", annual_deductible=Decimal("25000.00"), deductible_satisfied_ytd=Decimal("5000.00"), annual_maximum=Decimal("300000.00"))
    sec = _make_policy(policy_id="S1", annual_deductible=Decimal("0.00"), deductible_rollover_rule="full_credit", secondary_cob_method="standard_cob")
    res = run_coordinated_settlement("PAT-1", "Test", "Surgery", _surgery_lines(), prim, sec)
    assert res.primary_eob.primary_payment == Decimal("300000.00")
    assert res.secondary_eob.secondary_payment == Decimal("150000.00")
    assert res.dual_patient_liability == Decimal("0.00")
    assert res.accounting_equation_valid is True


def test_deductible_credit_applied_and_not_applied():
    prim = _make_policy(policy_id="P1", annual_deductible=Decimal("25000.00"), deductible_satisfied_ytd=Decimal("5000.00"), annual_maximum=Decimal("300000.00"))
    sec_credit = _make_policy(policy_id="S1", annual_deductible=Decimal("25000.00"), deductible_rollover_rule="partial_credit", deductible_credit_ratio=Decimal("0.50"), secondary_cob_method="remaining_cost_sharing")
    sec_nocredit = _make_policy(policy_id="S2", annual_deductible=Decimal("25000.00"), deductible_rollover_rule="no_credit", secondary_cob_method="remaining_cost_sharing")

    r_credit = run_coordinated_settlement("PAT-1", "Test", "Surgery", _surgery_lines(), prim, sec_credit)
    r_nocredit = run_coordinated_settlement("PAT-1", "Test", "Surgery", _surgery_lines(), prim, sec_nocredit)

    assert r_credit.secondary_eob.deductible_credit_applied == Decimal("10000.00")
    assert r_credit.secondary_eob.deductible_applied == Decimal("15000.00")
    assert r_nocredit.secondary_eob.deductible_credit_applied == Decimal("0.00")
    assert r_nocredit.secondary_eob.deductible_applied == Decimal("25000.00")
    assert r_credit.secondary_eob.secondary_payment > r_nocredit.secondary_eob.secondary_payment


def test_rounding_edge_cases_and_exact_partition():
    lines = [
        ProcedureLineInput(cpt_code="97161", description="Eval", billed_amount=Decimal("333.33"), service_type="OUTPATIENT_PT"),
        ProcedureLineInput(cpt_code="97110", description="Ex", billed_amount=Decimal("666.67"), service_type="OUTPATIENT_PT"),
    ]
    prim = _make_policy(
        annual_deductible=Decimal("100.01"),
        coinsurance_insurer_share=Decimal("0.777"),
        coinsurance_patient_share=Decimal("0.223"),
        copayment_amount=Decimal("33.33"),
    )
    sec = _make_policy(
        annual_deductible=Decimal("50.00"),
        coinsurance_insurer_share=Decimal("0.80"),
        coinsurance_patient_share=Decimal("0.20"),
    )
    res = run_coordinated_settlement("PAT-2", "Priya", "PT", lines, prim, sec)
    assert res.accounting_equation_valid is True
    assert res.accounting_equation_check["discrepancy"] == Decimal("0.00")


def test_cob_overpayment_prevention():
    final_sec, reduction = enforce_cob_limit(
        primary_payment=Decimal("400000.00"),
        proposed_secondary_payment=Decimal("100000.00"),
        cob_allowed_limit=Decimal("450000.00"),
    )
    assert final_sec == Decimal("50000.00")
    assert reduction == Decimal("50000.00")


def test_secondary_adjudication_requires_primary_eob():
    sec = _make_policy()
    with pytest.raises(ValueError, match="Primary EOB"):
        adjudicate_secondary_claim(_surgery_lines(), sec, None)  # type: ignore


def test_accounting_equation_with_contractual_writeoff():
    prim = _make_policy(
        procedure_coverage={
            "29888": {"covered": True, "allowed_ratio": "0.80"},
            "29881": {"covered": True, "allowed_ratio": "0.80"},
        }
    )
    sec = _make_policy(
        procedure_coverage={
            "29888": {"covered": True, "allowed_ratio": "0.80"},
            "29881": {"covered": True, "allowed_ratio": "0.80"},
        }
    )
    res = run_coordinated_settlement("PAT-1", "Aarav", "ACL", _surgery_lines(), prim, sec)
    assert res.contractual_writeoff == Decimal("90000.00")
    assert res.accounting_equation_valid is True


def test_format_inr():
    assert format_inr(Decimal("350000.00")) == "₹3,50,000.00"
    assert format_inr(Decimal("30000.00")) == "₹30,000.00"
    assert format_inr(Decimal("1234567.89")) == "₹12,34,567.89"
