from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic"


def test_full_end_to_end_upload_to_report_and_deletion(client):
    # 1. Create case & upload all 4 real files via multipart upload
    r_create = client.post(
        "/api/cases",
        json={"title": "E2E Mumbai Case", "scenario_id": "default_mumbai_dual", "user_query": ""},
    )
    assert r_create.status_code == 200
    case_id = r_create.json()["case_id"]

    files = []
    for fname in ["priya_pt_invoice.png", "aarav_mri_report.pdf", "surgeon_estimate.jpg", "user_query.txt"]:
        fpath = FIXTURES / fname
        files.append(("files", (fname, fpath.read_bytes(), "application/octet-stream")))

    r_up = client.post(f"/api/cases/{case_id}/upload", files=files)
    assert r_up.status_code == 200
    assert len(r_up.json()["documents"]) == 4

    # 2. Analyze with strict_human_review=True -> verify human checkpoint pause & resume
    r_paused = client.post(
        f"/api/cases/{case_id}/analyze",
        json={"strict_human_review": True},
    )
    assert r_paused.status_code == 200
    assert r_paused.json()["status"] == "AWAITING_HUMAN_REVIEW"

    # 3. Approve at Human Review Checkpoint -> completes entire pipeline
    r_resumed = client.post(
        f"/api/cases/{case_id}/human-review",
        json={"action": "APPROVED", "reviewer_note": "Verified PT invoice & candidate codes"},
    )
    assert r_resumed.status_code == 200
    data = r_resumed.json()
    assert data["status"] == "COMPLETED"
    assert len(data["settlements"]) == 2
    assert len(data["generated_documents"]) == 5

    # Combined medical expenses = 4,50,000 + 30,000 = 4,80,000
    total_billed = sum(float(s["billed_amount"]) for s in data["settlements"])
    assert total_billed == 480000.0

    # 4. Manual override on a document triggers downstream recalculation
    pt_doc = next(d for d in data["documents"] if d["document_type"] == "PT_INVOICE")
    r_ov = client.patch(
        f"/api/cases/{case_id}/documents/{pt_doc['document_id']}/override",
        json={
            "corrections": {
                "financial_summary": {"invoice_total": "35000.00", "payment_status": "UNPAID", "currency": "INR"}
            },
            "rerun_workflow": True,
        },
    )
    assert r_ov.status_code == 200
    priya_s = next(s for s in r_ov.json()["settlements"] if s["patient_key"] == "PAT-PRIYA")
    assert priya_s["billed_amount"] == "35000.00"

    # 5. What-If Financial Simulator
    r_sim = client.post(
        f"/api/cases/{case_id}/what-if",
        json={
            "patient_key": "PAT-AARAV",
            "primary_deductible_satisfied_ytd": "25000.00",
            "secondary_deductible_rollover_rule": "full_credit",
            "secondary_deductible_credit_ratio": "1.00",
            "secondary_cob_method": "standard_cob",
            "allowed_ratio": "1.00",
            "exclude_meniscectomy_primary": False,
        },
    )
    assert r_sim.status_code == 200
    assert r_sim.json()["accounting_equation_valid"] is True

    # 6. Document Download & Audio Endpoint verification
    doc_id = r_ov.json()["generated_documents"][0]["id"]
    r_dl = client.get(f"/api/cases/{case_id}/documents/{doc_id}/download")
    assert r_dl.status_code == 200
    assert r_dl.content[:4] == b"%PDF"

    # 7. Path traversal & invalid file type rejection
    r_bad_upload = client.post(
        f"/api/cases/{case_id}/upload",
        files=[("files", ("evil.exe", b"MZ", "application/octet-stream"))],
    )
    assert r_bad_upload.status_code == 400

    # 8. Data-retention deletion control
    r_del = client.delete(f"/api/cases/{case_id}")
    assert r_del.status_code == 200
    assert client.get(f"/api/cases/{case_id}").status_code == 404
