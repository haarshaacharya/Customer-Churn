from __future__ import annotations

import time
import uuid

from fastapi.testclient import TestClient


def test_real_telco_7043_preloaded_pipeline_performance(client: TestClient, cleanup_registry: dict) -> None:
    """Exercise preloaded 7,043-row Telco dataset end-to-end and verify bulk persistence speed."""
    suffix = uuid.uuid4().hex[:8]
    reg = client.post(
        "/auth/register",
        json={
            "company_name": f"Telco Bench {suffix}",
            "name": "Perf Analyst",
            "email": f"perf_{suffix}@example.com",
            "password": "Password123!",
        },
    )
    assert reg.status_code == 201
    cleanup_registry["company_ids"].append(reg.json()["user"]["company_id"])
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Check preloaded availability & sample download
    pre = client.get("/datasets/preloaded", headers=headers)
    assert pre.status_code == 200
    telco_entry = next(x for x in pre.json() if x["name"] == "telco")
    assert telco_entry["available"] is True

    sample_dl = client.get("/datasets/sample", headers=headers)
    assert sample_dl.status_code == 200
    assert b"customerID" in sample_dl.content[:512]

    # Import preloaded Telco dataset
    imp = client.post("/datasets/preloaded/telco", headers=headers)
    assert imp.status_code == 200, imp.text
    ds_id = imp.json()["dataset_id"]
    assert imp.json()["validation"]["total_rows"] == 7043

    # Train + Evaluate + Batch Predict + Batch SHAP + Batch Retention Seed
    t0 = time.perf_counter()
    tr = client.post(
        f"/models/train/{ds_id}",
        headers=headers,
        json={"run_predictions": True, "async_mode": False},
    )
    elapsed = time.perf_counter() - t0
    assert tr.status_code == 200, tr.text
    assert tr.json()["prediction_summary"]["total_customers"] == 7043
    assert elapsed < 90.0, f"7,043-row training+SHAP pipeline took too long: {elapsed:.2f}s"

    run_id = tr.json()["training_run_id"]

    # Verify SQL pagination works cleanly on 7,043 rows
    page1 = client.get(f"/predictions/{run_id}?page=1&page_size=25&sort_by=revenue_at_risk", headers=headers)
    assert page1.status_code == 200
    assert page1.json()["total"] == 7043
    items = page1.json()["items"]
    assert len(items) == 25
    assert items[0]["expected_revenue_at_risk"] >= items[-1]["expected_revenue_at_risk"]

    # Verify retention_tracking auto-seeded all 7,043 rows
    ret = client.get(f"/retention/revenue/summary/{run_id}", headers=headers)
    assert ret.status_code == 200
    assert ret.json()["total_customers"] == 7043
    assert ret.json()["pending_customers"] == 7043
    assert ret.json()["total_monthly_revenue_at_risk"] > 0
