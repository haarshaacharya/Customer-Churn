
import argparse
import json
import re

import joblib
import numpy as np
import pandas as pd
import shap

from pathlib import Path
from sqlalchemy import text
from sklearn.model_selection import train_test_split

from src.database import engine
from src.models.report_registry import register_generated_report


BASE_DIR = Path(__file__).resolve().parents[2]


def get_risk_level(probability):
    if probability >= 0.70:
        return "high"
    elif probability >= 0.40:
        return "medium"
    return "low"


def readable_feature_name(feature):
    """Convert encoded model feature names into readable labels."""

    feature = str(feature).strip()

    feature = re.sub(
        r"^(num|cat|numeric|categorical)__",
        "",
        feature,
        flags=re.IGNORECASE
    )

    replacements = {
        "tenure": "Customer Tenure",
        "monthlycharges": "Monthly Charges",
        "totalcharges": "Total Charges",
        "seniorcitizen": "Senior Citizen",
        "onlinesecurity": "Online Security",
        "onlinebackup": "Online Backup",
        "deviceprotection": "Device Protection",
        "techsupport": "Technical Support",
        "paperlessbilling": "Paperless Billing",
        "paymentmethod": "Payment Method",
        "internetservice": "Internet Service",
        "phoneservice": "Phone Service",
        "multiplelines": "Multiple Lines",
        "streamingtv": "Streaming TV",
        "streamingmovies": "Streaming Movies",
    }

    if feature.lower() in replacements:
        return replacements[feature.lower()]

    categorical_features = {
        "contract": "Contract",
        "internetservice": "Internet Service",
        "paymentmethod": "Payment Method",
        "phoneservice": "Phone Service",
        "multiplelines": "Multiple Lines",
        "onlinesecurity": "Online Security",
        "onlinebackup": "Online Backup",
        "deviceprotection": "Device Protection",
        "techsupport": "Technical Support",
        "streamingtv": "Streaming TV",
        "streamingmovies": "Streaming Movies",
    }

    for prefix in sorted(categorical_features, key=len, reverse=True):

        if feature.lower().startswith(prefix + "_"):
            category = feature[len(prefix) + 1:].strip()
            readable_name = categorical_features[prefix]

            return f"{readable_name}: {category.replace('_', ' ').title()}"

    feature = feature.replace("_", " ")
    feature = re.sub(r"\s+", " ", feature).strip()

    return feature.title()


def explain_model(dataset_id, training_run_id):

    model_dir = BASE_DIR / "models" / "datasets" / dataset_id
    model_path = model_dir / "best_churn_model.pkl"

    if not model_path.exists():
        raise FileNotFoundError(f"Model not found: {model_path}")

    # Verify dataset and training run
    with engine.connect() as connection:

        dataset = connection.execute(
            text("""
                SELECT id, cleaned_storage_path
                FROM datasets
                WHERE id = :dataset_id
            """),
            {"dataset_id": dataset_id}
        ).mappings().first()

        training_run = connection.execute(
            text("""
                SELECT id, dataset_id, training_status
                FROM model_training_runs
                WHERE id = :training_run_id
            """),
            {"training_run_id": training_run_id}
        ).mappings().first()

    if not dataset:
        raise ValueError("Dataset not found.")

    if not training_run:
        raise ValueError("Training run not found.")

    if str(training_run["dataset_id"]) != dataset_id:
        raise ValueError("Training run does not belong to this dataset.")

    if training_run["training_status"] != "completed":
        raise ValueError("Model training is not completed.")

    if not dataset["cleaned_storage_path"]:
        raise ValueError("Cleaned dataset path is missing.")

    data_path = Path(dataset["cleaned_storage_path"])

    if not data_path.is_absolute():
        data_path = BASE_DIR / data_path

    if not data_path.exists():
        raise FileNotFoundError(f"Dataset not found: {data_path}")

    # Load cleaned dataset
    df = pd.read_csv(data_path)

    if "Churn" not in df.columns:
        raise ValueError("Churn column is missing.")

    df = df.dropna(subset=["Churn"]).copy()

    if "customerID" in df.columns:
        customer_ids = df["customerID"].astype(str)
    else:
        customer_ids = pd.Series(
            [f"customer_{i}" for i in range(len(df))]
        )

    if "MonthlyCharges" not in df.columns:
        raise ValueError("MonthlyCharges column is missing.")

    df["MonthlyCharges"] = pd.to_numeric(
        df["MonthlyCharges"], errors="coerce"
    )

    if df["MonthlyCharges"].isna().any():
        raise ValueError(
            "MonthlyCharges contains missing or invalid values."
        )

    # Features only: never include Churn in model input
    X = df.drop(
        columns=["Churn", "customerID"],
        errors="ignore"
    )

    y = df["Churn"].map({"No": 0, "Yes": 1})

    if y.isna().any():
        raise ValueError("Unexpected values found in Churn column.")

    # Recreate training split for SHAP background data
    X_dev, X_test, y_dev, y_test = train_test_split(
        X,
        y,
        test_size=0.20,
        random_state=42,
        stratify=y
    )

    X_train, X_validation, y_train, y_validation = train_test_split(
        X_dev,
        y_dev,
        test_size=0.25,
        random_state=42,
        stratify=y_dev
    )

    # Load existing trained pipeline
    model = joblib.load(model_path)

    preprocessor = model.named_steps["preprocessor"]
    classifier = model.named_steps["classifier"]

    # Transform training data for SHAP
    X_train_processed = preprocessor.transform(X_train)

    if hasattr(X_train_processed, "toarray"):
        X_train_processed = X_train_processed.toarray()

    feature_names = preprocessor.get_feature_names_out()

    # Predict all eligible customers
    probabilities = model.predict_proba(X)[:, 1]
    predictions = model.predict(X)

    results = []

    for i in range(len(df)):

        probability = float(probabilities[i])
        risk_level = get_risk_level(probability)

        monthly_charges = float(df["MonthlyCharges"].iloc[i])

        revenue_at_risk = monthly_charges * probability

        results.append({
            "customer_id": str(customer_ids.iloc[i]),
            "churn_probability": probability,
            "risk_level": risk_level,
            "predicted_churn": bool(predictions[i]),
            "monthly_charges": monthly_charges,
            "expected_revenue_at_risk": revenue_at_risk,
            "actual_churn": str(df["Churn"].iloc[i])
        })

    # Create SHAP explainer
    background = X_train_processed[:100]

    explainer = shap.LinearExplainer(
        classifier,
        background
    )

    base_value = explainer.expected_value

    if hasattr(base_value, "__len__"):
        base_value = base_value[-1]

    base_value = float(base_value)

    # Process SHAP in batches to limit memory usage
    output_dir = BASE_DIR / "data" / "processed" / dataset_id
    output_dir.mkdir(parents=True, exist_ok=True)

    shap_records = []

    X_processed = preprocessor.transform(X)

    for start in range(0, len(df), 256):

        end = min(start + 256, len(df))

        batch = X_processed[start:end]

        if hasattr(batch, "toarray"):
            batch = batch.toarray()

        shap_result = explainer(batch)
        shap_values = shap_result.values

        if shap_values.ndim == 3:
            shap_values = shap_values[:, :, 1]

        for offset, values in enumerate(shap_values):

            customer_index = start + offset

            customer_shap = pd.DataFrame({
                "feature": feature_names,
                "shap_value": values
            })

            customer_shap = customer_shap.sort_values(
                "shap_value",
                key=abs,
                ascending=False
            )

            top_reasons = customer_shap.head(5)

            reasons = []

            for row in top_reasons.itertuples():

                reasons.append({
                    "feature": readable_feature_name(row.feature),
                    "shap_value": float(row.shap_value),
                    "effect": (
                        "increases churn risk"
                        if row.shap_value > 0
                        else "reduces churn risk"
                    )
                })

            positive_reasons = [
                reason["feature"]
                for reason in reasons
                if reason["shap_value"] > 0
            ]

            if positive_reasons:
                explanation_text = (
                    "Factors increasing this customer's churn risk include: "
                    + ", ".join(positive_reasons[:3])
                    + "."
                )
            else:
                explanation_text = (
                    "The strongest SHAP factors do not increase "
                    "this customer's churn risk."
                )

            shap_records.append({
                "customer_id": results[customer_index]["customer_id"],
                "base_value": base_value,
                "feature_importance": reasons,
                "explanation_text": explanation_text
            })

        print(f"SHAP processed: {end}/{len(df)} customers")

    # Save prediction CSV
    prediction_path = output_dir / "all_customer_predictions.csv"

    predictions_df = pd.DataFrame(results)
    predictions_df.to_csv(prediction_path, index=False)

    # Save individual SHAP CSV
    shap_path = output_dir / "all_customer_shap_explanations.csv"

    pd.DataFrame([
        {
            "customer_id": record["customer_id"],
            "explanation": record["explanation_text"],
            "top_reasons": json.dumps(record["feature_importance"])
        }
        for record in shap_records
    ]).to_csv(shap_path, index=False)

    # Automatically register generated CSV reports
    register_generated_report(
        dataset_id,
        "All Customer Predictions",
        "csv",
        prediction_path
    )

    register_generated_report(
        dataset_id,
        "SHAP Explanations",
        "csv",
        shap_path
    )

    # Save to PostgreSQL using concurrency-safe UPSERT
    with engine.begin() as connection:

        for prediction, shap_record in zip(results, shap_records):

            customer_id = prediction["customer_id"]

            prediction_explanation = {
                "churn_probability": prediction["churn_probability"],
                "risk_level": prediction["risk_level"],
                "monthly_charges": prediction["monthly_charges"],
                "expected_revenue_at_risk": prediction[
                    "expected_revenue_at_risk"
                ],
                "actual_churn": prediction["actual_churn"],
                "top_reasons": shap_record["feature_importance"]
            }

            prediction_id = connection.execute(
                text("""
                    INSERT INTO model_predictions (
                        training_run_id,
                        customer_id,
                        churn_probability,
                        risk_level,
                        predicted_churn,
                        prediction_explanation
                    )
                    VALUES (
                        :training_run_id,
                        :customer_id,
                        :probability,
                        :risk_level,
                        :predicted_churn,
                        CAST(:explanation AS JSONB)
                    )
                    ON CONFLICT (training_run_id, customer_id)
                    DO UPDATE SET
                        churn_probability = EXCLUDED.churn_probability,
                        risk_level = EXCLUDED.risk_level,
                        predicted_churn = EXCLUDED.predicted_churn,
                        prediction_explanation =
                            EXCLUDED.prediction_explanation
                    RETURNING id
                """),
                {
                    "training_run_id": training_run_id,
                    "customer_id": customer_id,
                    "probability": prediction["churn_probability"],
                    "risk_level": prediction["risk_level"],
                    "predicted_churn": prediction["predicted_churn"],
                    "explanation": json.dumps(prediction_explanation)
                }
            ).scalar_one()

            # Insert or update SHAP explanation
            shap_data = {
                "prediction_id": prediction_id,
                "base_value": shap_record["base_value"],
                "feature_importance": json.dumps(
                    shap_record["feature_importance"]
                ),
                "explanation_text": shap_record["explanation_text"]
            }

            connection.execute(
                text("""
                    INSERT INTO shap_explanations (
                        prediction_id,
                        base_value,
                        feature_importance,
                        explanation_text
                    )
                    VALUES (
                        :prediction_id,
                        :base_value,
                        CAST(:feature_importance AS JSONB),
                        :explanation_text
                    )
                    ON CONFLICT (prediction_id)
                    DO UPDATE SET
                        base_value = EXCLUDED.base_value,
                        feature_importance = EXCLUDED.feature_importance,
                        explanation_text = EXCLUDED.explanation_text
                """),
                shap_data
            )

    # Final summary
    print("\n========== PREDICTION SUMMARY ==========")
    print("Total customers:", len(results))
    print("High risk:", sum(r["risk_level"] == "high" for r in results))
    print("Medium risk:", sum(r["risk_level"] == "medium" for r in results))
    print("Low risk:", sum(r["risk_level"] == "low" for r in results))

    print(
        "Total expected revenue at risk:",
        round(sum(r["expected_revenue_at_risk"] for r in results), 2)
    )

    print("\nCSV saved:", prediction_path)
    print("SHAP CSV saved:", shap_path)
    print("PostgreSQL predictions and explanations saved.")
    print("Prediction process completed successfully!")


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Predict churn for all customers and save SHAP explanations."
    )

    parser.add_argument("--dataset-id", required=True)
    parser.add_argument("--training-run-id", required=True)

    args = parser.parse_args()

    explain_model(
        args.dataset_id,
        args.training_run_id
    )
