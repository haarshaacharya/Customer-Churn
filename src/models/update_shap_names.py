
import json
import re
import pandas as pd

from pathlib import Path
from sqlalchemy import text

from src.database import engine


BASE_DIR = Path(__file__).resolve().parents[2]

DATASET_ID = "69aa146a-1bc6-45fa-b2e6-3e7ab9aac10b"
TRAINING_RUN_ID = "b833538a-4561-4baf-a4c0-8a3075d00bcd"

CSV_PATH = (
    BASE_DIR
    / "data"
    / "processed"
    / DATASET_ID
    / "all_customer_shap_explanations.csv"
)


def readable_old_feature(feature):
    """Convert old SHAP labels into readable feature names."""

    feature = str(feature).strip()

    feature = re.sub(
        r"^(Numeric|Categorical)\s+",
        "",
        feature,
        flags=re.IGNORECASE
    ).strip()

    special = {
        "tenure": "Customer Tenure",
        "monthly charges": "Monthly Charges",
        "total charges": "Total Charges",
        "senior citizen": "Senior Citizen",
        "internet service dsl": "Internet Service: DSL",
        "internet service fiber optic": "Internet Service: Fiber Optic",
        "contract month-to-month": "Contract: Month-To-Month",
        "contract one year": "Contract: One Year",
        "contract two year": "Contract: Two Year",
        "paperless billing yes": "Paperless Billing: Yes",
        "paperless billing no": "Paperless Billing: No",
        "payment method electronic check": "Payment Method: Electronic Check",
        "payment method mailed check": "Payment Method: Mailed Check",
        "payment method bank transfer automatic": "Payment Method: Bank Transfer (Automatic)",
        "payment method credit card automatic": "Payment Method: Credit Card (Automatic)",
    }

    key = feature.lower()

    if key in special:
        return special[key]

    # General categorical labels
    categorical = [
        "Online Security",
        "Online Backup",
        "Device Protection",
        "Tech Support",
        "Phone Service",
        "Multiple Lines",
        "Streaming TV",
        "Streaming Movies",
        "Partner",
        "Dependents",
        "Gender",
    ]

    for name in categorical:
        if key.startswith(name.lower() + " "):
            value = feature[len(name):].strip()
            return f"{name}: {value.title()}"

    return feature.title()


def update_reasons(reasons):
    """Update feature names without changing SHAP values or effects."""

    updated = []

    for reason in reasons:
        item = dict(reason)
        item["feature"] = readable_old_feature(item["feature"])
        updated.append(item)

    return updated


def build_explanation(reasons):
    increasing = [
        item["feature"]
        for item in reasons
        if item.get("effect") == "increases churn risk"
    ]

    reducing = [
        item["feature"]
        for item in reasons
        if item.get("effect") == "reduces churn risk"
    ]

    parts = []

    if increasing:
        parts.append(
            "Factors increasing this customer's churn risk include: "
            + ", ".join(increasing) + "."
        )

    if reducing:
        parts.append(
            "Factors reducing this customer's churn risk include: "
            + ", ".join(reducing) + "."
        )

    return " ".join(parts) if parts else "No major SHAP factors identified."


def main():

    if not CSV_PATH.exists():
        raise FileNotFoundError(f"CSV not found: {CSV_PATH}")

    df = pd.read_csv(CSV_PATH)

    if len(df) != 7043:
        raise ValueError(
            f"Expected 7043 CSV rows, found {len(df)}. Stopping safely."
        )

    updates = []

    for _, row in df.iterrows():

        reasons = json.loads(row["top_reasons"])
        reasons = update_reasons(reasons)
        explanation = build_explanation(reasons)

        updates.append({
            "customer_id": str(row["customer_id"]),
            "reasons": reasons,
            "explanation": explanation
        })

    if len({x["customer_id"] for x in updates}) != len(updates):
        raise ValueError("Duplicate customer IDs found in CSV.")

    # Update PostgreSQL in one transaction.
    with engine.begin() as connection:

        db_count = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM model_predictions
                WHERE training_run_id = :run_id
            """),
            {"run_id": TRAINING_RUN_ID}
        ).scalar_one()

        if db_count != len(updates):
            raise ValueError(
                f"Database has {db_count} predictions; "
                f"CSV has {len(updates)}. Stopping safely."
            )

        for item in updates:

            reasons_json = json.dumps(item["reasons"])

            result = connection.execute(
                text("""
                    UPDATE model_predictions
                    SET prediction_explanation =
                        jsonb_set(
                            COALESCE(prediction_explanation, '{}'::jsonb),
                            '{top_reasons}',
                            CAST(:reasons AS JSONB),
                            true
                        )
                    WHERE training_run_id = :run_id
                      AND customer_id = :customer_id
                """),
                {
                    "reasons": reasons_json,
                    "run_id": TRAINING_RUN_ID,
                    "customer_id": item["customer_id"]
                }
            )

            if result.rowcount != 1:
                raise ValueError(
                    f"Prediction update mismatch: {item['customer_id']}"
                )

            result = connection.execute(
                text("""
                    UPDATE shap_explanations
                    SET
                        feature_importance = CAST(:reasons AS JSONB),
                        explanation_text = :explanation
                    WHERE prediction_id = (
                        SELECT id
                        FROM model_predictions
                        WHERE training_run_id = :run_id
                          AND customer_id = :customer_id
                    )
                """),
                {
                    "reasons": reasons_json,
                    "explanation": item["explanation"],
                    "run_id": TRAINING_RUN_ID,
                    "customer_id": item["customer_id"]
                }
            )

            if result.rowcount != 1:
                raise ValueError(
                    f"SHAP update mismatch: {item['customer_id']}"
                )

    # Save CSV after successful database transaction.
    df["top_reasons"] = [
        json.dumps(item["reasons"]) for item in updates
    ]
    df["explanation"] = [
        item["explanation"] for item in updates
    ]

    temp_path = CSV_PATH.with_suffix(".tmp")
    df.to_csv(temp_path, index=False)
    temp_path.replace(CSV_PATH)

    print("\n========== SHAP NAME REPAIR ==========")
    print("CSV rows updated:", len(df))
    print("Database predictions updated:", len(updates))
    print("SHAP explanations updated:", len(updates))
    print("Model retrained: No")
    print("SHAP recalculated: No")
    print("Status: SUCCESS")


if __name__ == "__main__":
    main()
