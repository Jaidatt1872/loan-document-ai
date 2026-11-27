from fastapi.testclient import TestClient


def test_applicant_crud_and_search(
    client: TestClient,
    officer_headers: dict[str, str],
    admin_headers: dict[str, str],
) -> None:
    # Create applicant
    create_resp = client.post(
        "/api/v1/applicants",
        headers=officer_headers,
        json={
            "full_name": "Rohan Kulkarni",
            "date_of_birth": "1991-06-15",
            "email": "rohan.k@example.com",
            "phone": "+91-9876543210",
            "employment_type": "salaried",
            "employer_name": "Apex FinTech Pvt Ltd",
            "monthly_income": "125000.00",
            "loan_type": "home_loan",
            "loan_amount_requested": "4500000.00",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    applicant_id = created["id"]
    assert created["applicant_code"].startswith("APP-")
    assert len(created["loan_applications"]) == 1
    assert created["loan_applications"][0]["status"] == "pending"

    # Retrieve applicant
    get_resp = client.get(f"/api/v1/applicants/{applicant_id}", headers=officer_headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["full_name"] == "Rohan Kulkarni"

    # Search and filter
    list_resp = client.get(
        "/api/v1/applicants?search=Kulkarni&loan_type=home_loan",
        headers=officer_headers,
    )
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1

    # Update applicant and loan status
    patch_resp = client.patch(
        f"/api/v1/applicants/{applicant_id}",
        headers=officer_headers,
        json={"application_status": "in_review", "review_notes": "Awaiting salary slips"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["loan_applications"][0]["status"] == "in_review"

    # Loan officer cannot delete applicant; admin can
    delete_denied = client.delete(f"/api/v1/applicants/{applicant_id}", headers=officer_headers)
    assert delete_denied.status_code == 403

    delete_ok = client.delete(f"/api/v1/applicants/{applicant_id}", headers=admin_headers)
    assert delete_ok.status_code == 204


def test_unauthenticated_applicant_access_blocked(client: TestClient) -> None:
    resp = client.get("/api/v1/applicants")
    assert resp.status_code == 401
