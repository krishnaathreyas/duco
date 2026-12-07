from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable
import uuid

from backend.financial.models import (
    CoordinatedSettlementResult,
    LineExplainability,
    PolicyFinancialProfile,
    PrimaryEOBResult,
    ProcedureLineInput,
    ScenarioComparisonOutcome,
    SecondaryEOBResult,
)

TWO_PLACES = Decimal("0.01")
ZERO = Decimal("0.00")
ONE = Decimal("1.00")


def to_money(value: Decimal | int | float | str) -> Decimal:
    """Quantize any numeric input cleanly to 2 decimal places using ROUND_HALF_UP."""
    if isinstance(value, float):
        value = str(value)
    return Decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def format_inr(amount: Decimal) -> str:
    """Format Decimal amount using Indian numbering system (e.g., ₹3,50,000.00)."""
    amt = to_money(amount)
    negative = amt < ZERO
    amt = abs(amt)
    integer_part, dec_part = f"{amt:.2f}".split(".")
    if len(integer_part) <= 3:
        formatted = integer_part
    else:
        last_three = integer_part[-3:]
        rest = integer_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        formatted = ",".join(reversed(groups)) + "," + last_three
    prefix = "-₹" if negative else "₹"
    return f"{prefix}{formatted}.{dec_part}"


# 1. Eligible expense calculation
def calculate_eligible_expenses(
    lines: Iterable[ProcedureLineInput],
    policy: PolicyFinancialProfile,
) -> tuple[Decimal, Decimal, Decimal, Decimal, list[dict], list[str]]:
    """
    Compute (billed_total, allowed_total, excluded_total, contractual_writeoff_total,
             line_breakdowns, reasons).
    Non-covered exclusions vs in-network contractual write-offs are strictly separated
    so non-covered amounts are never double-counted.
    """
    billed_total = ZERO
    allowed_total = ZERO
    excluded_total = ZERO
    writeoff_total = ZERO
    breakdowns: list[dict] = []
    reasons: list[str] = []

    for line in lines:
        line_billed = to_money(line.billed_amount)
        billed_total += line_billed
        cov = policy.procedure_coverage.get(line.cpt_code, {"covered": True, "allowed_ratio": "1.00"})
        is_covered = bool(cov.get("covered", True))
        allowed_ratio = Decimal(str(cov.get("allowed_ratio", "1.00")))

        if not is_covered:
            line_allowed = ZERO
            line_excluded = line_billed
            line_writeoff = ZERO
            reasons.append(
                f"CPT {line.cpt_code} ({line.description}) is excluded under {policy.plan_name}: {format_inr(line_excluded)}."
            )
        else:
            line_allowed = to_money(line_billed * allowed_ratio)
            line_excluded = ZERO
            line_writeoff = to_money(line_billed - line_allowed)
            if line_writeoff > ZERO:
                reasons.append(
                    f"In-network fee schedule adjustment for CPT {line.cpt_code}: "
                    f"allowed {format_inr(line_allowed)} of {format_inr(line_billed)} "
                    f"(provider write-off {format_inr(line_writeoff)})."
                )

        allowed_total += line_allowed
        excluded_total += line_excluded
        writeoff_total += line_writeoff
        breakdowns.append(
            {
                "cpt_code": line.cpt_code,
                "description": line.description,
                "billed_amount": str(line_billed),
                "covered": is_covered,
                "allowed_amount": str(line_allowed),
                "excluded_amount": str(line_excluded),
                "contractual_writeoff": str(line_writeoff),
            }
        )

    return (
        to_money(billed_total),
        to_money(allowed_total),
        to_money(excluded_total),
        to_money(writeoff_total),
        breakdowns,
        reasons,
    )


# 2. Deductible application
def apply_deductible(
    allowed_amount: Decimal,
    annual_deductible: Decimal,
    deductible_satisfied_ytd: Decimal,
    deductible_credit: Decimal = ZERO,
) -> tuple[Decimal, Decimal]:
    """
    Apply remaining annual deductible (after optional COB deductible credit) to allowed_amount.
    Returns (deductible_applied, remaining_allowed_after_deductible).
    """
    allowed = max(ZERO, to_money(allowed_amount))
    effective_satisfied = min(
        to_money(annual_deductible),
        to_money(deductible_satisfied_ytd) + max(ZERO, to_money(deductible_credit)),
    )
    remaining_deductible = max(ZERO, to_money(annual_deductible - effective_satisfied))
    deductible_applied = min(allowed, remaining_deductible)
    remaining_allowed = to_money(allowed - deductible_applied)
    return to_money(deductible_applied), remaining_allowed


# 3. Copayment calculation
def calculate_copayment(
    remaining_after_deductible: Decimal,
    configured_copayment: Decimal,
) -> tuple[Decimal, Decimal]:
    """
    Apply configured copayment (bounded by remaining allowed amount).
    Returns (copayment_applied, remaining_for_coinsurance).
    """
    remaining = max(ZERO, to_money(remaining_after_deductible))
    copay = min(remaining, max(ZERO, to_money(configured_copayment)))
    return to_money(copay), to_money(remaining - copay)


# 4. Coinsurance calculation
def calculate_coinsurance(
    cost_sharing_base: Decimal,
    insurer_share: Decimal,
    patient_share: Decimal,
) -> tuple[Decimal, Decimal]:
    """
    Split cost_sharing_base between insurer benefit and patient coinsurance.
    Returns (insurer_coinsurance_benefit, patient_coinsurance).
    """
    base = max(ZERO, to_money(cost_sharing_base))
    # Enforce exact partition so rounding never creates a 1-paisa drift
    insurer_benefit = to_money(base * Decimal(str(insurer_share)))
    patient_coinsurance = to_money(base - insurer_benefit)
    return insurer_benefit, patient_coinsurance


# 9. Remaining annual benefit
def calculate_remaining_annual_benefit(
    annual_maximum: Decimal,
    benefit_used_ytd: Decimal,
    proposed_payment: Decimal,
) -> tuple[Decimal, Decimal, Decimal]:
    """
    Cap proposed_payment by remaining annual benefit maximum.
    Returns (capped_payment, excess_over_max, remaining_benefit_after).
    """
    available = max(ZERO, to_money(annual_maximum - benefit_used_ytd))
    proposed = max(ZERO, to_money(proposed_payment))
    capped = min(proposed, available)
    excess = to_money(proposed - capped)
    remaining_after = to_money(available - capped)
    return to_money(capped), excess, remaining_after


# 10. Deductible accumulation & rollover credit
def accumulate_deductible(
    primary_deductible_applied: Decimal,
    secondary_policy: PolicyFinancialProfile,
) -> Decimal:
    """
    Compute deductible credit granted by secondary policy based on its explicit rollover rule.
    Never assumes automatic rollover without an explicit configured rule.
    """
    applied = max(ZERO, to_money(primary_deductible_applied))
    rule = secondary_policy.deductible_rollover_rule
    if rule == "no_credit":
        return ZERO
    if rule == "full_credit":
        return min(applied, secondary_policy.annual_deductible)
    if rule in ("partial_credit", "plan_specific"):
        ratio = max(ZERO, min(ONE, Decimal(str(secondary_policy.deductible_credit_ratio))))
        return min(to_money(applied * ratio), secondary_policy.annual_deductible)
    return ZERO


# 7. COB limit enforcement
def enforce_cob_limit(
    primary_payment: Decimal,
    proposed_secondary_payment: Decimal,
    cob_allowed_limit: Decimal,
) -> tuple[Decimal, Decimal]:
    """
    Ensure combined primary + secondary payments never exceed the applicable COB allowed expense.
    Returns (final_secondary_payment, cob_reduction_applied).
    """
    max_remaining = max(ZERO, to_money(cob_allowed_limit - primary_payment))
    proposed = max(ZERO, to_money(proposed_secondary_payment))
    final_secondary = min(proposed, max_remaining)
    reduction = to_money(proposed - final_secondary)
    return to_money(final_secondary), reduction


# 8. Patient liability
def calculate_patient_liability(
    eligible_expense: Decimal,
    primary_payment: Decimal,
    secondary_payment: Decimal,
    contractual_writeoff: Decimal = ZERO,
) -> Decimal:
    """
    Compute final patient liability consistent with the accounting equation:
    Eligible expense = Primary payment + Secondary payment + Patient responsibility + contractual_writeoff.
    """
    liability = to_money(
        eligible_expense - primary_payment - secondary_payment - contractual_writeoff
    )
    return max(ZERO, liability)


# 5. Primary insurer adjudication
def adjudicate_primary_claim(
    lines: list[ProcedureLineInput],
    primary_policy: PolicyFinancialProfile,
    eob_id: str | None = None,
) -> PrimaryEOBResult:
    """Deterministically adjudicate claim under the primary insurer policy."""
    billed, allowed, excluded, writeoff, breakdowns, reasons = calculate_eligible_expenses(
        lines, primary_policy
    )
    deductible_applied, after_ded = apply_deductible(
        allowed,
        primary_policy.annual_deductible,
        primary_policy.deductible_satisfied_ytd,
    )
    copay_applied, after_copay = calculate_copayment(after_ded, primary_policy.copayment_amount)
    insurer_benefit, patient_coins = calculate_coinsurance(
        after_copay,
        primary_policy.coinsurance_insurer_share,
        primary_policy.coinsurance_patient_share,
    )
    primary_payment, excess_over_max, remaining_benefit = calculate_remaining_annual_benefit(
        primary_policy.annual_maximum,
        primary_policy.benefit_used_ytd,
        insurer_benefit,
    )
    if excess_over_max > ZERO:
        reasons.append(
            f"Primary annual benefit cap ({format_inr(primary_policy.annual_maximum)}) reached: "
            f"{format_inr(excess_over_max)} shifted to remaining responsibility."
        )
    if deductible_applied > ZERO:
        reasons.append(f"Primary annual deductible applied: {format_inr(deductible_applied)}.")
    if copay_applied > ZERO:
        reasons.append(f"Primary copayment applied: {format_inr(copay_applied)}.")
    if patient_coins > ZERO:
        reasons.append(
            f"Primary patient coinsurance ({int(primary_policy.coinsurance_patient_share * 100)}%): "
            f"{format_inr(patient_coins)}."
        )

    # Patient responsibility under primary = allowed - primary_payment + excluded
    patient_resp = to_money((allowed - primary_payment) + excluded)
    updated_ded_ytd = to_money(primary_policy.deductible_satisfied_ytd + deductible_applied)

    return PrimaryEOBResult(
        eob_id=eob_id or f"EOB-PRIM-{uuid.uuid4().hex[:8].upper()}",
        policy_id=primary_policy.policy_id,
        insurer_id=primary_policy.insurer_id,
        billed_amount=billed,
        allowed_amount=allowed,
        excluded_amount=excluded,
        contractual_writeoff=writeoff,
        deductible_applied=deductible_applied,
        copayment_applied=copay_applied,
        coinsurance_applied=patient_coins,
        primary_payment=primary_payment,
        patient_responsibility=patient_resp,
        remaining_annual_benefit=remaining_benefit,
        updated_deductible_satisfied_ytd=updated_ded_ytd,
        adjustment_reasons=reasons,
        line_breakdowns=breakdowns,
    )


# 6. Secondary insurer adjudication (MUST consume Primary EOB)
def adjudicate_secondary_claim(
    lines: list[ProcedureLineInput],
    secondary_policy: PolicyFinancialProfile,
    primary_eob: PrimaryEOBResult,
    eob_id: str | None = None,
) -> SecondaryEOBResult:
    """
    Deterministically adjudicate secondary COB claim strictly using the Primary EOB.
    Supports standard_cob, carve_out, and remaining_cost_sharing coordination methods,
    and configurable deductible rollover rules.
    """
    if primary_eob is None or not primary_eob.eob_id:
        raise ValueError("Secondary adjudication requires a valid Primary EOB.")

    billed, sec_allowed, sec_excluded, sec_writeoff, _breakdowns, reasons = (
        calculate_eligible_expenses(lines, secondary_policy)
    )

    deductible_credit = accumulate_deductible(primary_eob.deductible_applied, secondary_policy)
    if deductible_credit > ZERO:
        reasons.append(
            f"Deductible rollover rule '{secondary_policy.deductible_rollover_rule}' credited "
            f"{format_inr(deductible_credit)} from primary deductible."
        )
    else:
        reasons.append(
            f"Deductible rollover rule '{secondary_policy.deductible_rollover_rule}': no primary deductible credit applied."
        )

    # Calculate what secondary would allow as standalone primary
    sec_ded_applied, after_sec_ded = apply_deductible(
        sec_allowed,
        secondary_policy.annual_deductible,
        secondary_policy.deductible_satisfied_ytd,
        deductible_credit=deductible_credit,
    )
    sec_copay, after_sec_copay = calculate_copayment(
        after_sec_ded, secondary_policy.copayment_amount
    )
    sec_standalone_benefit, sec_patient_coins = calculate_coinsurance(
        after_sec_copay,
        secondary_policy.coinsurance_insurer_share,
        secondary_policy.coinsurance_patient_share,
    )

    method = secondary_policy.secondary_cob_method
    # Unpaid allowed balance after primary payment, measured against highest covered allowed amount
    combined_allowed_ceiling = max(primary_eob.allowed_amount, sec_allowed)
    unpaid_allowed_balance = max(ZERO, to_money(combined_allowed_ceiling - primary_eob.primary_payment))

    if method == "carve_out":
        # Carve-out: secondary calculates its standalone benefit and subtracts primary payment
        proposed_secondary = max(ZERO, to_money(sec_standalone_benefit - primary_eob.primary_payment))
        reasons.append(
            f"Carve-out COB method: standalone benefit {format_inr(sec_standalone_benefit)} "
            f"minus primary payment {format_inr(primary_eob.primary_payment)}."
        )
    elif method == "remaining_cost_sharing":
        # Applies secondary coinsurance only to unpaid balance after secondary deductible
        rem_after_ded, _ = apply_deductible(
            unpaid_allowed_balance,
            secondary_policy.annual_deductible,
            secondary_policy.deductible_satisfied_ytd,
            deductible_credit=deductible_credit,
        )
        # Note: apply_deductible returns (ded_applied, remaining_after_ded)
        rem_ded_applied = rem_after_ded
        rem_base = max(ZERO, to_money(unpaid_allowed_balance - rem_ded_applied))
        proposed_secondary, _ = calculate_coinsurance(
            rem_base,
            secondary_policy.coinsurance_insurer_share,
            secondary_policy.coinsurance_patient_share,
        )
        sec_ded_applied = rem_ded_applied
        reasons.append(
            f"Remaining-cost-sharing COB method applied to unpaid balance {format_inr(unpaid_allowed_balance)}."
        )
    else:
        # Standard COB (Non-Duplication): pays lesser of standalone benefit and unpaid allowed balance
        proposed_secondary = min(sec_standalone_benefit, unpaid_allowed_balance)
        reasons.append(
            f"Standard COB method: lesser of standalone benefit ({format_inr(sec_standalone_benefit)}) "
            f"and unpaid allowed balance ({format_inr(unpaid_allowed_balance)})."
        )

    # Apply annual maximum cap on secondary
    benefit_capped, sec_excess, remaining_benefit = calculate_remaining_annual_benefit(
        secondary_policy.annual_maximum,
        secondary_policy.benefit_used_ytd,
        proposed_secondary,
    )
    if sec_excess > ZERO:
        reasons.append(
            f"Secondary annual benefit cap ({format_inr(secondary_policy.annual_maximum)}) reduced payment by {format_inr(sec_excess)}."
        )

    # Enforce strict COB overpayment ceiling
    final_secondary, cob_cap_reduction = enforce_cob_limit(
        primary_eob.primary_payment,
        benefit_capped,
        combined_allowed_ceiling,
    )
    if cob_cap_reduction > ZERO:
        reasons.append(
            f"COB limit enforcement prevented overpayment by capping {format_inr(cob_cap_reduction)}."
        )

    # Final contractual writeoff is the non-covered discount from the highest covered allowed ceiling
    effective_writeoff = to_money(billed - combined_allowed_ceiling - sec_excluded)
    effective_writeoff = max(ZERO, effective_writeoff)

    final_patient_resp = calculate_patient_liability(
        billed,
        primary_eob.primary_payment,
        final_secondary,
        contractual_writeoff=effective_writeoff,
    )
    updated_ded_ytd = to_money(secondary_policy.deductible_satisfied_ytd + sec_ded_applied)

    return SecondaryEOBResult(
        eob_id=eob_id or f"EOB-SEC-{uuid.uuid4().hex[:8].upper()}",
        policy_id=secondary_policy.policy_id,
        insurer_id=secondary_policy.insurer_id,
        primary_eob_id=primary_eob.eob_id,
        billed_amount=billed,
        allowed_amount=sec_allowed,
        excluded_amount=sec_excluded,
        contractual_writeoff=effective_writeoff,
        deductible_credit_applied=deductible_credit,
        deductible_applied=sec_ded_applied,
        copayment_applied=sec_copay,
        coinsurance_applied=sec_patient_coins,
        secondary_payment=final_secondary,
        patient_responsibility=final_patient_resp,
        remaining_annual_benefit=remaining_benefit,
        updated_deductible_satisfied_ytd=updated_ded_ytd,
        cob_cap_applied=cob_cap_reduction,
        adjustment_reasons=reasons,
    )


def validate_accounting_equation(
    eligible_expense: Decimal,
    primary_payment: Decimal,
    secondary_payment: Decimal,
    patient_responsibility: Decimal,
    non_covered_adjustments: Decimal,
) -> tuple[bool, dict[str, Decimal]]:
    """
    Verify:
      Eligible expense = Primary payment + Secondary payment + Patient responsibility + non_covered_adjustments
    """
    lhs = to_money(eligible_expense)
    rhs = to_money(
        primary_payment + secondary_payment + patient_responsibility + non_covered_adjustments
    )
    diff = to_money(lhs - rhs)
    return (
        diff == ZERO,
        {
            "eligible_expense": lhs,
            "primary_payment": to_money(primary_payment),
            "secondary_payment": to_money(secondary_payment),
            "patient_responsibility": to_money(patient_responsibility),
            "non_covered_adjustments": to_money(non_covered_adjustments),
            "rhs_total": rhs,
            "discrepancy": diff,
        },
    )


def run_coordinated_settlement(
    patient_key: str,
    patient_name: str,
    medical_event: str,
    lines: list[ProcedureLineInput],
    primary_policy: PolicyFinancialProfile,
    secondary_policy: PolicyFinancialProfile,
) -> CoordinatedSettlementResult:
    """
    Execute full primary -> secondary COB settlement, validate the accounting equation,
    compare permissible COB optimization alternatives (without violating primary/secondary order),
    and emit line-by-line Explain My Bill narratives.
    """
    primary_eob = adjudicate_primary_claim(lines, primary_policy)
    secondary_eob = adjudicate_secondary_claim(lines, secondary_policy, primary_eob)

    eligible_expense = primary_eob.billed_amount
    non_covered_adj = secondary_eob.contractual_writeoff
    excluded_amt = secondary_eob.excluded_amount

    eq_valid, eq_check = validate_accounting_equation(
        eligible_expense=eligible_expense,
        primary_payment=primary_eob.primary_payment,
        secondary_payment=secondary_eob.secondary_payment,
        patient_responsibility=secondary_eob.patient_responsibility,
        non_covered_adjustments=non_covered_adj,
    )

    baseline_liability = primary_eob.patient_responsibility
    dual_liability = secondary_eob.patient_responsibility
    patient_savings = to_money(baseline_liability - dual_liability)

    savings_explanation = (
        f"Under primary-only coverage ({primary_policy.plan_name}), {patient_name}'s liability is "
        f"{format_inr(baseline_liability)}. Coordinating secondary coverage ({secondary_policy.plan_name}) "
        f"using the '{secondary_policy.secondary_cob_method}' COB method and '{secondary_policy.deductible_rollover_rule}' "
        f"deductible rule adds {format_inr(secondary_eob.secondary_payment)} in secondary benefits, reducing out-of-pocket "
        f"responsibility to {format_inr(dual_liability)} (total savings: {format_inr(patient_savings)})."
    )

    # Compare permissible alternative COB configurations under the configured primary -> secondary order
    alternatives: list[ScenarioComparisonOutcome] = []
    for label, rollover, ratio, cob_method in [
        ("Configured Plan Rules (Active)", secondary_policy.deductible_rollover_rule, secondary_policy.deductible_credit_ratio, secondary_policy.secondary_cob_method),
        ("Permissible Alt: Full Deductible Credit + Standard COB", "full_credit", ONE, "standard_cob"),
        ("Permissible Alt: Strict No Credit + Carve-Out", "no_credit", ZERO, "carve_out"),
    ]:
        alt_sec = secondary_policy.model_copy(
            update={
                "deductible_rollover_rule": rollover,
                "deductible_credit_ratio": ratio,
                "secondary_cob_method": cob_method,
            }
        )
        alt_eob = adjudicate_secondary_claim(lines, alt_sec, primary_eob)
        alternatives.append(
            ScenarioComparisonOutcome(
                scenario_label=label,
                rollover_rule=rollover,
                cob_method=cob_method,
                primary_payment=primary_eob.primary_payment,
                secondary_payment=alt_eob.secondary_payment,
                patient_responsibility=alt_eob.patient_responsibility,
                savings_vs_baseline=to_money(baseline_liability - alt_eob.patient_responsibility),
                permissible=True,
                note="Respects contractual primary-first COB order.",
            )
        )

    explain_items = [
        LineExplainability(
            item_key="billed_amount",
            label="Total Billed Charges",
            amount=eligible_expense,
            formula=" + ".join(f"{l.cpt_code}: {format_inr(l.billed_amount)}" for l in lines),
            plain_language_explanation=f"Sum of all billed/estimated procedure lines for {medical_event}.",
        ),
        LineExplainability(
            item_key="primary_deductible",
            label="Primary Deductible Applied",
            amount=primary_eob.deductible_applied,
            formula=f"min(Allowed {format_inr(primary_eob.allowed_amount)}, Remaining Deductible {format_inr(max(ZERO, primary_policy.annual_deductible - primary_policy.deductible_satisfied_ytd))})",
            plain_language_explanation=f"{primary_policy.plan_name} has a {format_inr(primary_policy.annual_deductible)} annual deductible with {format_inr(primary_policy.deductible_satisfied_ytd)} already satisfied YTD.",
            source_policy_id=primary_policy.policy_id,
        ),
        LineExplainability(
            item_key="primary_payment",
            label="Primary Insurer Payment",
            amount=primary_eob.primary_payment,
            formula=f"min(Coinsurance {int(primary_policy.coinsurance_insurer_share*100)}% after deductible/copay, Remaining Annual Max {format_inr(max(ZERO, primary_policy.annual_maximum - primary_policy.benefit_used_ytd))})",
            plain_language_explanation=f"{primary_policy.insurer_name} pays first as {patient_name}'s primary insurer, capped by its {format_inr(primary_policy.annual_maximum)} annual limit.",
            source_policy_id=primary_policy.policy_id,
        ),
        LineExplainability(
            item_key="secondary_payment",
            label="Secondary Insurer Payment (COB)",
            amount=secondary_eob.secondary_payment,
            formula=f"COB({secondary_policy.secondary_cob_method}, credit={format_inr(secondary_eob.deductible_credit_applied)}) capped at unpaid allowed balance",
            plain_language_explanation=f"{secondary_policy.insurer_name} evaluates the Primary EOB ({primary_eob.eob_id}) and pays {format_inr(secondary_eob.secondary_payment)} toward remaining eligible costs without exceeding 100% of allowed expenses.",
            source_policy_id=secondary_policy.policy_id,
        ),
        LineExplainability(
            item_key="patient_responsibility",
            label="Final Patient Liability",
            amount=dual_liability,
            formula=f"{format_inr(eligible_expense)} - {format_inr(primary_eob.primary_payment)} - {format_inr(secondary_eob.secondary_payment)} - {format_inr(non_covered_adj)}",
            plain_language_explanation="Remaining amount owed by the patient after both insurers have adjudicated and contractual adjustments are applied.",
        ),
    ]

    return CoordinatedSettlementResult(
        patient_key=patient_key,
        patient_name=patient_name,
        medical_event=medical_event,
        primary_policy_id=primary_policy.policy_id,
        secondary_policy_id=secondary_policy.policy_id,
        billed_amount=eligible_expense,
        eligible_expense=eligible_expense,
        contractual_writeoff=non_covered_adj,
        excluded_amount=excluded_amt,
        primary_eob=primary_eob,
        secondary_eob=secondary_eob,
        baseline_patient_liability=baseline_liability,
        dual_patient_liability=dual_liability,
        patient_savings=patient_savings,
        savings_explanation=savings_explanation,
        accounting_equation_valid=eq_valid,
        accounting_equation_check=eq_check,
        alternative_scenarios=alternatives,
        explain_my_bill=explain_items,
    )
