from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.preprocessing.clean import clean_dataset
from src.preprocessing.eda import compute_eda_summary
from src.preprocessing.validate import validate_csv


def test_validate_empty_csv_fails(tmp_path: Path) -> None:
    empty = tmp_path / "empty.csv"
    empty.write_bytes(b"")
    rep, df = validate_csv(empty)
    assert rep["validation_status"] == "failed"
    assert df is None


def test_validate_telco_with_missing_required_column_fails(tmp_path: Path) -> None:
    csv_path = tmp_path / "bad_telco.csv"
    csv_path.write_text(
        "cust_code,gender,SeniorCitizen,Partner,Dependents,tenure,PhoneService,MultipleLines,"
        "InternetService,OnlineSecurity,OnlineBackup,DeviceProtection,TechSupport,StreamingTV,"
        "StreamingMovies,Contract,PaperlessBilling,PaymentMethod,MonthlyCharges,TotalCharges,Churn\n"
        "C1,Female,0,Yes,No,5,Yes,No,DSL,Yes,No,No,No,No,No,Month-to-month,Yes,Electronic check,50.0,250.0,No\n",
        encoding="utf-8",
    )
    rep, _ = validate_csv(csv_path, dataset_type="telco")
    assert rep["validation_status"] == "failed"
    assert "customerID" in rep["missing_required_columns"]


def test_validate_bank_churn_schema_and_cleaning(tmp_path: Path) -> None:
    csv_path = tmp_path / "bank_sample.csv"
    rows = []
    for i in range(25):
        exited = 1 if i % 3 == 0 else 0
        rows.append(
            f"{1000 + i},650,{'France' if i % 2 == 0 else 'Germany'},Female,{30 + i % 20},"
            f"{1 + i % 10},{50000 + i * 1000},2,1,{i % 2},{60000 + i * 500},{exited}"
        )
    # Duplicate first row to verify dedup
    rows.append(rows[0])
    header = "CustomerId,CreditScore,Geography,Gender,Age,Tenure,Balance,NumOfProducts,HasCrCard,IsActiveMember,EstimatedSalary,Exited\n"
    csv_path.write_text(header + "\n".join(rows) + "\n", encoding="utf-8")

    rep, _ = validate_csv(csv_path, dataset_type="auto", require_target=True)
    assert rep["dataset_type"] == "bank_churn"
    assert rep["validation_status"] == "passed"
    assert rep["duplicate_rows"] == 1
    assert rep["data_quality_score"] > 90.0

    out_clean = tmp_path / "bank_cleaned.csv"
    clean_rep = clean_dataset(csv_path, output_path=out_clean)
    assert clean_rep["duplicates_removed"] == 1
    assert clean_rep["final_rows"] == 25
    assert clean_rep["imputation_deferred_to_pipeline"] is True

    eda = compute_eda_summary(out_clean)
    assert eda["total_rows"] == 25
    assert eda["overall_churn_rate"] is not None


def test_validate_unlabelled_custom_csv(tmp_path: Path) -> None:
    csv_path = tmp_path / "unlabelled_saas.csv"
    csv_path.write_text(
        "customer_id,monthly_revenue,tenure_months,support_tickets,plan_tier\n"
        "A1,99.5,12,1,Pro\n"
        "A2,49.0,3,4,Starter\n",
        encoding="utf-8",
    )
    rep, _ = validate_csv(csv_path, dataset_type="custom", require_target=False)
    assert rep["validation_status"] == "passed"
    assert rep["is_labelled"] is False
    assert rep["id_column"] == "customer_id"
    assert rep["revenue_column"] == "monthly_revenue"


def test_clean_never_imputes_target_column(tmp_path: Path) -> None:
    csv_path = tmp_path / "missing_target.csv"
    csv_path.write_text(
        "customer_id,monthly_revenue,tenure_months,Churn\n"
        "C1,50.0,10,No\n"
        "C2,80.0,2,\n"
        "C3,90.0,4,Yes\n",
        encoding="utf-8",
    )
    out_clean = tmp_path / "cleaned.csv"
    clean_dataset(csv_path, output_path=out_clean)
    df_clean = pd.read_csv(out_clean)
    assert df_clean["Churn"].isna().sum() == 1
