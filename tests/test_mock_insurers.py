def test_all_mock_insurer_endpoints_and_eob_flow(client):
    # 1. GET /api/policies/{policy_id}
    r_pol_a = client.get("/api/policies/PLAN-A-INS1")
    r_pol_b = client.get("/api/policies/PLAN-B-INS2")
    assert r_pol_a.status_code == 200
    assert r_pol_b.status_code == 200
    assert r_pol_a.json()["insurer_id"] == "INSURER_1"
    assert r_pol_b.json()["insurer_id"] == "INSURER_2"
    assert r_pol_a.json()["is_mock"] is True

    # 2. POST /api/eligibility/check
    r_elig = client.post(
        "/api/eligibility/check",
        json={
            "policy_id": "PLAN-B-INS2",
            "patient_id": "PAT-AARAV",
            "service_type": "INPATIENT_SURGERY",
            "cpt_codes": ["29888", "29881"],
        },
    )
    assert r_elig.status_code == 200
    assert r_elig.json()["eligible"] is True
    assert r_elig.json()["member_role"] == "PRIMARY_POLICYHOLDER"

    # 3. POST /api/claims/submit
    lines = [
        {"cpt_code": "29888", "description": "ACL", "billed_amount": "350000.00"},
        {"cpt_code": "29881", "description": "Meniscus", "billed_amount": "100000.00"},
    ]
    r_sub = client.post(
        "/api/claims/submit",
        json={"claim_id": "CLM-TEST-1", "policy_id": "PLAN-B-INS2", "patient_id": "PAT-AARAV", "lines": lines},
    )
    assert r_sub.status_code == 200
    assert r_sub.json()["status"] == "SUBMITTED"

    # 4. Secondary adjudication blocked without Primary EOB
    r_sec_fail = client.post(
        "/api/claims/secondary-adjudication",
        json={"claim_id": "CLM-TEST-1", "policy_id": "PLAN-A-INS1", "patient_id": "PAT-AARAV", "lines": lines},
    )
    assert r_sec_fail.status_code == 422

    # 5. POST /api/claims/primary-adjudication
    r_prim = client.post(
        "/api/claims/primary-adjudication",
        json={"claim_id": "CLM-TEST-1", "policy_id": "PLAN-B-INS2", "patient_id": "PAT-AARAV", "lines": lines},
    )
    assert r_prim.status_code == 200
    prim_eob = r_prim.json()
    assert prim_eob["primary_payment"] == "300000.00"

    # 6. POST /api/claims/secondary-adjudication consuming Primary EOB
    r_sec = client.post(
        "/api/claims/secondary-adjudication",
        json={
            "claim_id": "CLM-TEST-1",
            "policy_id": "PLAN-A-INS1",
            "patient_id": "PAT-AARAV",
            "lines": lines,
            "primary_eob": prim_eob,
        },
    )
    assert r_sec.status_code == 200
    assert r_sec.json()["primary_eob_id"] == prim_eob["eob_id"]

    # 7. GET /api/claims/{claim_id}/status & /eob
    r_status = client.get("/api/claims/CLM-TEST-1/status")
    assert r_status.status_code == 200
    r_eobs = client.get("/api/claims/CLM-TEST-1/eob")
    assert r_eobs.status_code == 200
    assert len(r_eobs.json()["eobs"]) == 2

    # 8. POST /api/preauth/check & /submit
    r_pa_chk = client.post(
        "/api/preauth/check",
        json={"policy_id": "PLAN-B-INS2", "service_type": "INPATIENT_SURGERY", "cpt_codes": ["29888"]},
    )
    assert r_pa_chk.status_code == 200
    assert r_pa_chk.json()["preauth_required"] is True

    r_pa_sub = client.post(
        "/api/preauth/submit",
        json={"policy_id": "PLAN-B-INS2", "patient_id": "PAT-AARAV", "adjudication_order": "PRIMARY"},
    )
    assert r_pa_sub.status_code == 200
    assert r_pa_sub.json()["status"] == "SUBMITTED_PENDING_REVIEW"


def test_primary_and_secondary_api_failure_simulation(client):
    client.put("/api/policies/PLAN-B-INS2/config", json={"patch": {}, "simulate_outage": True})
    r_fail = client.get("/api/policies/PLAN-B-INS2")
    assert r_fail.status_code == 503

    client.put("/api/policies/PLAN-B-INS2/config", json={"patch": {}, "simulate_outage": False})
    client.put("/api/policies/PLAN-A-INS1/config", json={"patch": {}, "simulate_outage": True})
    r_sec_fail = client.post(
        "/api/preauth/check",
        json={"policy_id": "PLAN-A-INS1", "service_type": "INPATIENT_SURGERY", "cpt_codes": ["29888"]},
    )
    assert r_sec_fail.status_code == 503


def test_configurable_scenarios_exist_and_activate(client):
    res = client.get("/api/scenarios")
    assert res.status_code == 200
    scenarios = res.json()["scenarios"]
    assert len(scenarios) >= 6  # Original + 5 additional scenarios
    for sc in scenarios:
        act = client.post(f"/api/scenarios/{sc['scenario_id']}/activate")
        assert act.status_code == 200
