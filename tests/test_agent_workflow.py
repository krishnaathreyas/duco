from pathlib import Path
from backend.agents.graph import build_duco_workflow
from backend.insurers.service import get_insurance_registry

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic"


def _base_inputs():
    return [
        {"document_id": "d1", "path": str(FIXTURES / "aarav_mri_report.pdf"), "original_filename": "aarav_mri_report.pdf", "is_synthetic_fixture": True},
        {"document_id": "d2", "path": str(FIXTURES / "surgeon_estimate.jpg"), "original_filename": "surgeon_estimate.jpg", "is_synthetic_fixture": True},
        {"document_id": "d3", "path": str(FIXTURES / "priya_pt_invoice.png"), "original_filename": "priya_pt_invoice.png", "is_synthetic_fixture": True},
        {"document_id": "d4", "path": str(FIXTURES / "user_query.txt"), "original_filename": "user_query.txt", "is_synthetic_fixture": True},
    ]


def test_workflow_executes_coding_lookup_and_cob_order():
    app = build_duco_workflow()
    res = app.invoke(
        {
            "case_id": "wf-test-01",
            "scenario_id": "default_mumbai_dual",
            "strict_human_review": False,
            "human_review_approved": False,
            "manual_overrides": {},
            "max_retries": 2,
            "retry_counts": {},
            "input_files": _base_inputs(),
        }
    )
    nodes = [e["node_name"] for e in res["trace_events"]]
    assert "coding_lookup" in nodes
    assert "cob_reasoning" in nodes
    assert "financial_opt" in nodes
    assert res["cob_decisions"]["PAT-AARAV"]["primary_policy_id"] == "PLAN-B-INS2"
    assert res["cob_decisions"]["PAT-PRIYA"]["primary_policy_id"] == "PLAN-A-INS1"
    assert all(s["accounting_equation_valid"] for s in res["settlements"])


def test_workflow_pauses_at_human_review_checkpoint():
    app = build_duco_workflow()
    res = app.invoke(
        {
            "case_id": "wf-test-02",
            "scenario_id": "default_mumbai_dual",
            "strict_human_review": True,
            "human_review_approved": False,
            "manual_overrides": {},
            "max_retries": 2,
            "retry_counts": {},
            "input_files": _base_inputs(),
        }
    )
    assert res["status"] == "AWAITING_HUMAN_REVIEW"
    assert len(res.get("settlements", [])) == 0


def test_workflow_retries_and_blocks_secondary_on_primary_api_failure():
    reg = get_insurance_registry()
    reg.apply_scenario("primary_api_failure_pending_eob")

    app = build_duco_workflow()
    res = app.invoke(
        {
            "case_id": "wf-test-03",
            "scenario_id": "primary_api_failure_pending_eob",
            "strict_human_review": False,
            "human_review_approved": False,
            "manual_overrides": {},
            "max_retries": 2,
            "retry_counts": {},
            "input_files": _base_inputs(),
        }
    )
    assert res["status"] == "PENDING_PRIMARY_EOB"
    assert res["pending_primary_eob"] is True
    assert len(res.get("secondary_eobs", {})) == 0
    retry_events = [e for e in res["trace_events"] if e["status"] == "RETRYING"]
    assert len(retry_events) == 2
