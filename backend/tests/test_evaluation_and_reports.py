from fastapi.testclient import TestClient


def test_evaluation_run_and_metrics_api(
    client: TestClient,
    officer_headers: dict[str, str],
) -> None:
    # Run real ground-truth evaluation against synthetic sample documents
    eval_resp = client.post("/api/v1/evaluations/run", headers=officer_headers)
    assert eval_resp.status_code == 201
    ev = eval_resp.json()
    assert ev["classification_accuracy"] >= 0.8
    assert ev["ocr_char_accuracy"] >= 0.8
    assert ev["extraction_f1"] >= 0.7
    assert ev["rag_retrieval_relevance"] >= 0.75

    # Evaluations list returns persisted run
    list_resp = client.get("/api/v1/evaluations", headers=officer_headers)
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    # Metrics API reflects real persisted evaluation data
    metrics_resp = client.get("/api/v1/metrics", headers=officer_headers)
    assert metrics_resp.status_code == 200
    summary = metrics_resp.json()["summary"]
    assert summary["ai_extraction_accuracy"] == ev["extraction_f1"]
    assert summary["classification_accuracy"] == ev["classification_accuracy"]


def test_pdf_verification_report_download(
    client: TestClient,
    officer_headers: dict[str, str],
) -> None:
    app_resp = client.post(
        "/api/v1/applicants",
        headers=officer_headers,
        json={
            "full_name": "Vikram Desai",
            "employment_type": "salaried",
            "employer_name": "Global Finance Ltd",
            "monthly_income": "95000.00",
            "loan_type": "personal_loan",
            "loan_amount_requested": "800000.00",
        },
    )
    applicant_id = app_resp.json()["id"]

    pdf_resp = client.get(f"/api/v1/reports/{applicant_id}", headers=officer_headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")
    assert len(pdf_resp.content) > 1000
