from __future__ import annotations

import uuid

from fastapi.testclient import TestClient


def test_complete_end_to_end_smartchurn_pipeline(client: TestClient, cleanup_registry: dict) -> None:
    suffix = uuid.uuid4().hex[:8]

    # 1. Health endpoint
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["database"] == "connected"

    # 2. Register company & authenticate
    reg = client.post(
        "/auth/register",
        json={
            "company_name": f"E2E Corp {suffix}",
            "name": "E2E Owner",
            "email": f"owner_{suffix}@example.com",
            "password": "Password123!",
        },
    )
    assert reg.status_code == 201, reg.text
    reg_data = reg.json()
    cleanup_registry["company_ids"].append(reg_data["user"]["company_id"])
    headers = {"Authorization": f"Bearer {reg_data['access_token']}"}

    # 3. Verify auto_fix=True does NOT bypass missing required columns
    bad_telco = (
        "wrong_id,gender,SeniorCitizen,Partner,Dependents,tenure,PhoneService,MultipleLines,"
        "InternetService,OnlineSecurity,OnlineBackup,DeviceProtection,TechSupport,StreamingTV,"
        "StreamingMovies,Contract,PaperlessBilling,PaymentMethod,MonthlyCharges,TotalCharges,Churn\n"
        "C1,Female,0,Yes,No,5,Yes,No,DSL,Yes,No,No,No,No,No,Month-to-month,Yes,Electronic check,50.0,250.0,No\n"
    ).encode("utf-8")
    bad_up = client.post(
        "/datasets/upload",
        headers=headers,
        data={"auto_fix": "true", "dataset_type": "telco"},
        files={"file": ("missing_col.csv", bad_telco, "text/csv")},
    )
    assert bad_up.status_code == 422

    # 4. Upload valid synthetic subscription CSV (60 rows with clear signal)
    rows = ["customer_id,MonthlyCharges,tenure,Contract,PaymentMethod,TechSupport,Churn"]
    for i in range(60):
        is_churn = i % 3 == 0
        mc = 95.0 + (i % 15) if is_churn else 35.0 + (i % 20)
        tenure = 2 + (i % 5) if is_churn else 36 + (i % 24)
        contract = "Month-to-month" if is_churn else "Two year"
        pay = "Electronic check" if is_churn else "Credit card (automatic)"
        tech = "No" if is_churn else "Yes"
        churn = "Yes" if is_churn else "No"
        rows.append(f"CUST-{1000 + i},{mc},{tenure},{contract},{pay},{tech},{churn}")
    csv_bytes = ("\n".join(rows) + "\n").encode("utf-8")

    up_res = client.post(
        "/datasets/upload",
        headers=headers,
        data={"auto_fix": "true"},
        files={"file": ("saas_e2e.csv", csv_bytes, "text/csv")},
    )
    assert up_res.status_code == 200, up_res.text
    dataset_id = up_res.json()["dataset_id"]

    # Check Data Health, Preview & EDA
    assert client.get(f"/datasets/{dataset_id}/health", headers=headers).status_code == 200
    assert client.get(f"/datasets/{dataset_id}/preview", headers=headers).status_code == 200
    eda_res = client.get(f"/datasets/{dataset_id}/eda", headers=headers)
    assert eda_res.status_code == 200
    assert eda_res.json()["total_rows"] == 60

    # 5. Start ML training + evaluation + predictions + SHAP + retention seeding
    train_res = client.post(
        f"/models/train/{dataset_id}",
        headers=headers,
        json={"run_predictions": True, "async_mode": False},
    )
    assert train_res.status_code == 200, train_res.text
    train_data = train_res.json()
    run_id = train_data["training_run_id"]
    assert train_data["training_status"] == "completed"
    assert train_data["prediction_summary"]["total_customers"] == 60

    # 6. Verify Model Comparison & AI Report Card
    comp_res = client.get(f"/models/runs/{run_id}/comparison", headers=headers)
    assert comp_res.status_code == 200
    # 3 models x 2 splits (validation & test) = 6 evaluation rows
    assert len(comp_res.json()["comparisons"]) == 6

    card_res = client.get(f"/models/runs/{run_id}/report-card", headers=headers)
    assert card_res.status_code == 200
    assert card_res.json()["grade"] in {"A", "B", "C", "D"}
    assert card_res.json()["test_metrics"]["roc_auc"] is not None

    # 7. Verify Predictions ranked by Revenue at Risk & Customer Detail + SHAP + Playbooks
    pred_list = client.get(f"/predictions/{run_id}?sort_by=revenue_at_risk", headers=headers)
    assert pred_list.status_code == 200
    items = pred_list.json()["items"]
    assert len(items) > 0
    assert items[0]["expected_revenue_at_risk"] >= items[-1]["expected_revenue_at_risk"]

    top_pred_id = items[0]["prediction_id"]
    detail_res = client.get(f"/predictions/detail/{top_pred_id}", headers=headers)
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert len(detail["shap"]["drivers"]) > 0
    assert len(detail["playbooks"]) > 0

    # Global SHAP
    global_shap = client.get(f"/explainability/{run_id}/global", headers=headers)
    assert global_shap.status_code == 200
    assert len(global_shap.json()["global_feature_importance"]) > 0

    # 8. What-If Simulation using the real trained pipeline
    whatif_res = client.post(
        f"/predictions/whatif/{run_id}",
        headers=headers,
        json={
            "prediction_id": top_pred_id,
            "interventions": {"Contract": "Two year", "tenure": 48},
        },
    )
    assert whatif_res.status_code == 200, whatif_res.text
    assert "simulated_probability" in whatif_res.json()
    assert "disclaimer" in whatif_res.json()

    # 9. Retention tracking: auto-created, Contacted -> 0 saved, Saved -> monthly/annual saved
    ret_list = client.get(f"/retention/{run_id}", headers=headers)
    assert ret_list.status_code == 200
    assert ret_list.json()["total_customers"] == 60

    contact_res = client.patch(
        f"/retention/{top_pred_id}",
        headers=headers,
        json={"retention_status": "Contacted"},
    )
    assert contact_res.status_code == 200
    assert contact_res.json()["record"]["monthly_revenue_saved"] == 0.0

    save_res = client.patch(
        f"/retention/{top_pred_id}",
        headers=headers,
        json={"retention_status": "Saved"},
    )
    assert save_res.status_code == 200
    saved_rec = save_res.json()["record"]
    assert saved_rec["retention_status"] == "retained"
    assert saved_rec["display_status"] == "Saved"
    assert saved_rec["monthly_revenue_saved"] == saved_rec["monthly_charges"]
    assert saved_rec["annual_revenue_saved"] == saved_rec["monthly_charges"] * 12

    # Idempotency: re-running predict must NOT wipe the Saved retention status!
    rerun = client.post(f"/models/runs/{run_id}/predict", headers=headers)
    assert rerun.status_code == 200
    summary = client.get(f"/retention/revenue/summary/{run_id}", headers=headers).json()
    assert summary["saved_customers"] == 1
    assert summary["total_monthly_revenue_saved"] == saved_rec["monthly_charges"]

    # 10. Generate PDF & CSV reports + download + Executive Brief + Dashboard
    brief = client.get(f"/reports/executive-brief/{run_id}", headers=headers)
    assert brief.status_code == 200
    assert len(brief.json()["top_accounts"]) == 5
    assert len(brief.json()["top_churn_reasons"]) == 3

    pdf_gen = client.post(
        f"/reports/generate/{run_id}",
        headers=headers,
        json={"report_format": "pdf"},
    )
    assert pdf_gen.status_code == 200
    dl_pdf = client.get(pdf_gen.json()["report"]["download_url"], headers=headers)
    assert dl_pdf.status_code == 200
    assert dl_pdf.content.startswith(b"%PDF")

    csv_gen = client.post(
        f"/reports/generate/{run_id}",
        headers=headers,
        json={"report_format": "csv"},
    )
    assert csv_gen.status_code == 200
    dl_csv = client.get(csv_gen.json()["report"]["download_url"], headers=headers)
    assert dl_csv.status_code == 200
    assert b"expected_revenue_at_risk" in dl_csv.content

    dash = client.get("/analytics/dashboard", headers=headers)
    assert dash.status_code == 200
    assert dash.json()["total_customers"] == 60
    assert dash.json()["revenue_saved"] == saved_rec["monthly_charges"]

    # 11. Unlabelled CSV scoring against trained model (no fake metrics!)
    unlabelled_csv = (
        "customer_id,MonthlyCharges,tenure,Contract,PaymentMethod,TechSupport\n"
        "NEW-1,105.0,1,Month-to-month,Electronic check,No\n"
        "NEW-2,30.0,60,Two year,Credit card (automatic),Yes\n"
    ).encode("utf-8")
    un_up = client.post(
        "/datasets/upload",
        headers=headers,
        data={"require_target": "false", "dataset_type": "custom"},
        files={"file": ("unlabelled_batch.csv", unlabelled_csv, "text/csv")},
    )
    assert un_up.status_code == 200, un_up.text
    un_ds_id = un_up.json()["dataset_id"]

    score_un = client.post(
        f"/models/runs/{run_id}/predict",
        headers=headers,
        json={"scoring_dataset_id": un_ds_id},
    )
    assert score_un.status_code == 200
    assert score_un.json()["total_customers"] == 2
