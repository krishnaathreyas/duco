from pathlib import Path
import shutil
from PIL import Image, ImageDraw
from backend.extraction.pipeline import DocumentExtractionPipeline

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic"


def test_extract_all_four_synthetic_documents():
    pipe = DocumentExtractionPipeline()

    mri = pipe.process_file(FIXTURES / "aarav_mri_report.pdf", is_synthetic_fixture=True)
    assert mri["structured"]["document_type"] == "MRI_REPORT"
    assert mri["structured"]["patient"] == "Aarav Sen"
    assert any("anterior cruciate ligament" in f.lower() for f in mri["structured"]["findings"])
    assert len(mri["structured"]["inferred_candidate_codes"]["icd10"]) >= 2

    est = pipe.process_file(FIXTURES / "surgeon_estimate.jpg", is_synthetic_fixture=True)
    assert est["structured"]["document_type"] == "SURGEON_ESTIMATE"
    assert est["structured"]["financial_summary"]["line_items_sum"] == "450000.00"
    assert est["structured"]["discrepancies"] == []

    pt = pipe.process_file(FIXTURES / "priya_pt_invoice.png", is_synthetic_fixture=True)
    assert pt["structured"]["document_type"] == "PT_INVOICE"
    assert pt["structured"]["patient"] == "Priya Sen"
    assert pt["structured"]["financial_summary"]["invoice_total"] == "30000.00"
    assert pt["requires_human_review"] is True
    assert len(pt["structured"]["inferred_candidate_codes"]["cpt"]) == 2

    qry = pipe.process_file(FIXTURES / "user_query.txt", is_synthetic_fixture=True)
    assert qry["structured"]["document_type"] == "USER_QUERY"


def test_misleading_filename_resilience(tmp_path):
    pipe = DocumentExtractionPipeline()
    misleading = tmp_path / "priya_random_receipt_999.pdf"
    shutil.copy2(FIXTURES / "aarav_mri_report.pdf", misleading)

    res = pipe.process_file(misleading, original_filename="priya_random_receipt_999.pdf")
    assert res["structured"]["document_type"] == "MRI_REPORT"
    assert res["structured"]["patient"] == "Aarav Sen"


def test_surgeon_estimate_discrepancy_flagged(tmp_path):
    img = Image.new("RGB", (900, 400), "#FFFFFF")
    d = ImageDraw.Draw(img)
    d.text((30, 30), "SURGICAL COST ESTIMATE - Patient: Aarav Sen", fill="#000000")
    d.text((30, 90), "29888 Arthroscopically aided ACL reconstruction INR 3,50,000", fill="#000000")
    d.text((30, 140), "29881 Knee arthroscopy with meniscectomy INR 1,00,000", fill="#000000")
    d.text((30, 200), "Total Estimated Cost: INR 5,00,000", fill="#000000")
    bad_jpg = tmp_path / "bad_estimate.jpg"
    img.save(bad_jpg, format="JPEG")

    pipe = DocumentExtractionPipeline()
    res = pipe.process_file(bad_jpg)
    assert res["structured"]["document_type"] == "SURGEON_ESTIMATE"
    assert len(res["structured"]["discrepancies"]) >= 1
    assert res["requires_human_review"] is True
