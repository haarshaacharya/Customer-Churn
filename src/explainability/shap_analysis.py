
import argparse
import json
import joblib
import shap
import pandas as pd

from pathlib import Path
from sqlalchemy import text

from sklearn.model_selection import train_test_split

from src.database import engine


BASE_DIR = Path(__file__).resolve().parents[2]


def explain_model(dataset_id, training_run_id):

    MODEL_DIR = BASE_DIR / "models" / "datasets" / dataset_id
    MODEL_PATH = MODEL_DIR / "best_churn_model.pkl"

    OUTPUT_DIR = BASE_DIR / "data" / "processed" / dataset_id
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Fetch dataset information
    with engine.connect() as connection:
        dataset = connection.execute(
            text("""
                SELECT cleaned_storage_path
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

    DATA_PATH = BASE_DIR / dataset["cleaned_storage_path"]

    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Dataset not found: {DATA_PATH}")

    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Model not found: {MODEL_PATH}")

    # Load dataset
    df = pd.read_csv(DATA_PATH)

    df = df.dropna(subset=["Churn"]).copy()

    # Preserve customer IDs for individual explanations
    if "customerID" in df.columns:
        customer_ids = df["customerID"].astype(str)
    else:
        customer_ids = pd.Series(
            [f"customer_{i}" for i in df.index],
            index=df.index
        )

    X = df.drop(
        columns=["Churn", "customerID"],
        errors="ignore"
    )

    y = df["Churn"].map({"No": 0, "Yes": 1})

    if y.isna().any():
        raise ValueError("Unexpected values found in Churn column.")

    # Recreate exact 60/20/20 split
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

    # Load trained pipeline
    model = joblib.load(MODEL_PATH)

    preprocessor = model.named_steps["preprocessor"]
    classifier = model.named_steps["classifier"]

    # Transform training and test data
    X_train_processed = preprocessor.transform(X_train)
    X_test_processed = preprocessor.transform(X_test)

    if hasattr(X_train_processed, "toarray"):
        X_train_processed = X_train_processed.toarray()

    if hasattr(X_test_processed, "toarray"):
        X_test_processed = X_test_processed.toarray()

    feature_names = preprocessor.get_feature_names_out()

    # Explain first 10 test customers
    sample_count = min(10, len(X_test_processed))

    background = X_train_processed[:100]
    samples = X_test_processed[:sample_count]

    explainer = shap.LinearExplainer(
        classifier,
        background
    )

    shap_values = explainer(samples)

    values = shap_values.values

    if values.ndim == 3:
        values = values[:, :, 1]

    base_value = explainer.expected_value

    if hasattr(base_value, "__len__"):
        base_value = base_value[-1]

    base_value = float(base_value)

    # Global feature importance
    importance = pd.DataFrame({
        "feature": feature_names,
        "mean_absolute_shap": abs(values).mean(axis=0)
    }).sort_values(
        "mean_absolute_shap",
        ascending=False
    )

    importance_path = OUTPUT_DIR / "shap_feature_importance.csv"
    importance.to_csv(importance_path, index=False)

    # Individual predictions
    probabilities = model.predict_proba(X_test.iloc[:sample_count])[:, 1]
    predictions = model.predict(X_test.iloc[:sample_count])

    customer_ids_test = customer_ids.loc[X_test.index[:sample_count]]

    individual_records = []

    # Save customer predictions and explanations
    with engine.begin() as connection:

        # Remove previous SHAP and prediction records for this run
        connection.execute(
            text("""
                DELETE FROM shap_explanations
                WHERE prediction_id IN (
                    SELECT id
                    FROM model_predictions
                    WHERE training_run_id = :training_run_id
                )
            """),
            {"training_run_id": training_run_id}
        )

        connection.execute(
            text("""
                DELETE FROM model_predictions
                WHERE training_run_id = :training_run_id
            """),
            {"training_run_id": training_run_id}
        )

        for i in range(sample_count):

            probability = float(probabilities[i])

            if probability >= 0.70:
                risk_level = "high"
            elif probability >= 0.40:
                risk_level = "medium"
            else:
                risk_level = "low"

            predicted_churn = bool(predictions[i])

            customer_id = str(customer_ids_test.iloc[i])

            customer_shap = pd.DataFrame({
                "feature": feature_names,
                "shap_value": values[i]
            })

            customer_shap = customer_shap.sort_values(
                "shap_value",
                key=abs,
                ascending=False
            )

            # Positive SHAP increases churn tendency
            top_reasons = customer_shap.head(5)

            reasons = [
                {
                    "feature": str(row.feature),
                    "shap_value": float(row.shap_value),
                    "effect": (
                        "increases churn risk"
                        if row.shap_value > 0
                        else "reduces churn risk"
                    )
                }
                for row in top_reasons.itertuples()
            ]

            positive_reasons = [
                str(row.feature)
                for row in top_reasons.itertuples()
                if row.shap_value > 0
            ]

            if positive_reasons:
                explanation_text = (
                    "The strongest factors increasing this customer's "
                    "churn risk include: "
                    + ", ".join(positive_reasons[:3])
                    + "."
                )
            else:
                explanation_text = (
                    "The strongest SHAP factors do not increase "
                    "this customer's churn risk."
                )

            prediction_explanation = {
                "churn_probability": probability,
                "risk_level": risk_level,
                "top_reasons": reasons
            }

            # Insert prediction
            prediction_result = connection.execute(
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
                        :churn_probability,
                        :risk_level,
                        :predicted_churn,
                        CAST(:prediction_explanation AS JSONB)
                    )
                    RETURNING id
                """),
                {
                    "training_run_id": training_run_id,
                    "customer_id": customer_id,
                    "churn_probability": probability,
                    "risk_level": risk_level,
                    "predicted_churn": predicted_churn,
                    "prediction_explanation": json.dumps(
                        prediction_explanation
                    )
                }
            )

            prediction_id = prediction_result.scalar_one()

            # Insert SHAP explanation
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
                """),
                {
                    "prediction_id": prediction_id,
                    "base_value": base_value,
                    "feature_importance": json.dumps(reasons),
                    "explanation_text": explanation_text
                }
            )

            individual_records.append({
                "customer_id": customer_id,
                "churn_probability": probability,
                "risk_level": risk_level,
                "predicted_churn": predicted_churn,
                "explanation": explanation_text
            })

    # Save individual explanations CSV
    individual_path = OUTPUT_DIR / "shap_customer_explanation.csv"

    pd.DataFrame(individual_records).to_csv(
        individual_path,
        index=False
    )

    print("\nTOP 10 CHURN INFLUENCING FEATURES")
    print("---------------------------------")
    print(importance.head(10).to_string(index=False))

    print("\nINDIVIDUAL CUSTOMER EXPLANATIONS")
    print("---------------------------------")

    for record in individual_records:
        print("\nCustomer:", record["customer_id"])
        print("Churn probability:", round(record["churn_probability"], 4))
        print("Risk level:", record["risk_level"])
        print("Explanation:", record["explanation"])

    print("\nGlobal importance saved:", importance_path)
    print("Individual explanations saved:", individual_path)
    print("PostgreSQL predictions and SHAP explanations saved.")
    print("SHAP analysis completed successfully!")


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Generate dataset-specific SHAP explanations."
    )

    parser.add_argument("--dataset-id", required=True)
    parser.add_argument("--training-run-id", required=True)

    args = parser.parse_args()

    explain_model(
        args.dataset_id,
        args.training_run_id
    )
