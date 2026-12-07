from decimal import Decimal
import fitz
from backend.reports.audio_generator import build_briefing_scripts, synthesize_audio_file
from backend.reports.pdf_generator import (
    generate_final_financial_report_pdf,
    generate_preauth_letter_pdf,
    generate_pt_claim_support_pdf,
)


def test_pdf_preauth_pt_and_final_report_compliance(tmp_path):
    prim_pdf = tmp_path / "primary_preauth.pdf"
    sec_pdf = tmp_path / "secondary_preauth.pdf"
    pt_pdf = tmp_path / "pt_support.pdf"
    fin_pdf = tmp_path / "final_report.pdf"

    generate_preauth_letter_pdf(
        prim_pdf,
        is_draft=True,
        adjudication_order="PRIMARY",
        insurer_name="Insurer 2",
        policy_id="PLAN-B-INS2",
        plan_name="Plan B",
        member_id="INS2-AAR-55201",
        patient_name="Aarav Sen",
        medical_event="ACL Surgery",
        extracted_findings=["Complete tear of ACL"],
        candidate_icd10=[{"code": "S83.519A", "system": "ICD-10-CM", "description": "ACL tear", "is_inferred": True}],
        procedures=[{"cpt_code": "29888", "description": "ACL reconstruction", "estimated_cost": "350000.00"}],
        estimated_total=Decimal("350000.00"),
        preauth_status="SUBMITTED_PENDING_REVIEW",
        primary_preauth_status=None,
        source_references=[{"filename": "aarav_mri_report.pdf", "page": 1}],
        missing_docs=[],
    )
    generate_preauth_letter_pdf(
        sec_pdf,
        is_draft=True,
        adjudication_order="SECONDARY",
        insurer_name="Insurer 1",
        policy_id="PLAN-A-INS1",
        plan_name="Plan A",
        member_id="INS1-DEP-88413",
        patient_name="Aarav Sen",
        medical_event="ACL Surgery",
        extracted_findings=["Complete tear of ACL"],
        candidate_icd10=[{"code": "S83.519A", "system": "ICD-10-CM", "description": "ACL tear", "is_inferred": True}],
        procedures=[{"cpt_code": "29888", "description": "ACL reconstruction", "estimated_cost": "350000.00"}],
        estimated_total=Decimal("350000.00"),
        preauth_status="PENDING_PRIMARY_AUTHORIZATION",
        primary_preauth_status="Insurer 2 Primary Status: SUBMITTED_PENDING_REVIEW (Pending Primary EOB)",
        source_references=[{"filename": "aarav_mri_report.pdf", "page": 1}],
        missing_docs=["Primary EOB"],
    )
    generate_pt_claim_support_pdf(
        pt_pdf,
        is_draft=True,
        patient_name="Priya Sen",
        primary_policy_id="PLAN-A-INS1",
        secondary_policy_id="PLAN-B-INS2",
        invoice_total=Decimal("30000.00"),
        payment_status="UNPAID",
        extracted_findings=["Chronic back pain"],
        candidate_cpt=[{"code": "97161", "description": "PT eval"}],
        candidate_icd10=[{"code": "M54.50", "description": "Low back pain"}],
        missing_fields=["Missing CPT codes"],
        source_references=[{"filename": "priya_pt_invoice.png", "page": 1}],
    )

    for pdf_file in (prim_pdf, sec_pdf, pt_pdf):
        assert pdf_file.exists() and pdf_file.stat().st_size > 500

    sec_text = fitz.open(str(sec_pdf))[0].get_text("text")
    assert "DRAFT" in sec_text
    assert "PENDING PRIMARY" in sec_text.upper()

    pt_text = fitz.open(str(pt_pdf))[0].get_text("text")
    assert "COMPLETED TREATMENT" in pt_text.upper()
    assert "NOT A FUTURE SURGERY PRE-AUTHORIZATION" in pt_text.upper()

    settlements = [
        {
            "patient_key": "PAT-AARAV",
            "patient_name": "Aarav Sen",
            "medical_event": "ACL Surgery",
            "primary_policy_id": "PLAN-B-INS2",
            "secondary_policy_id": "PLAN-A-INS1",
            "billed_amount": "450000.00",
            "baseline_patient_liability": "150000.00",
            "dual_patient_liability": "42000.00",
            "patient_savings": "108000.00",
            "accounting_equation_valid": True,
            "primary_eob": {"eob_id": "E1", "allowed_amount": "450000.00", "deductible_applied": "20000.00", "primary_payment": "300000.00", "adjustment_reasons": []},
            "secondary_eob": {"eob_id": "E2", "deductible_credit_applied": "10000.00", "secondary_payment": "108000.00", "adjustment_reasons": []},
        }
    ]
    generate_final_financial_report_pdf(
        fin_pdf,
        case_id="CASE-1",
        scenario_id="default_mumbai_dual",
        patients_cob=[{"full_name": "Aarav Sen", "primary_policy_id": "PLAN-B-INS2", "secondary_policy_id": "PLAN-A-INS1", "cob_rationale": "Employee first"}],
        settlements=settlements,
        pending_items=["Sign-off required"],
        source_references=[{"filename": "aarav_mri_report.pdf", "page": 1}],
    )
    assert fin_pdf.exists() and fin_pdf.stat().st_size > 1000

    scripts = build_briefing_scripts(settlements, ["Sign-off required"])
    assert "Aarav" in scripts["aarav"]
    assert "household" in scripts
    audio_res = synthesize_audio_file("Test audio briefing.", tmp_path / "test.wav")
    assert "provider" in audio_res
