
import argparse
import json
import joblib
import pandas as pd

from pathlib import Path
from sqlalchemy import text

from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix,
    classification_report
)

from src.database import engine
from src.models.report_registry import register_generated_report


BASE_DIR = Path(__file__).resolve().parents[2]


def evaluate_model(dataset_id, training_run_id):

    MODEL_DIR = BASE_DIR / "models" / "datasets" / dataset_id
    MODEL_PATH = MODEL_DIR / "best_churn_model.pkl"
    MODEL_INFO_PATH = MODEL_DIR / "model_info.pkl"
    OUTPUT_DIR = BASE_DIR / "data" / "processed" / dataset_id

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Fetch dataset paths from PostgreSQL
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
        raise ValueError("Dataset not found in database.")

    if not dataset["cleaned_storage_path"]:
        raise ValueError("Cleaned dataset path is missing.")

    if not training_run:
        raise ValueError("Training run not found in database.")

    if str(training_run["dataset_id"]) != dataset_id:
        raise ValueError("Training run does not belong to this dataset.")

    if training_run["training_status"] != "completed":
        raise ValueError("Model training is not completed.")

    DATA_PATH = BASE_DIR / dataset["cleaned_storage_path"]

    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Dataset file not found: {DATA_PATH}")

    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Trained model not found: {MODEL_PATH}")

    if not MODEL_INFO_PATH.exists():
        raise FileNotFoundError(
            f"Model information not found: {MODEL_INFO_PATH}"
        )

    # Load dataset and selected model
    df = pd.read_csv(DATA_PATH)
    model = joblib.load(MODEL_PATH)
    model_info = joblib.load(MODEL_INFO_PATH)

    # Prepare features and target
    df = df.dropna(subset=["Churn"]).copy()
    df = df.drop(columns=["customerID"], errors="ignore")

    X = df.drop(columns=["Churn"])
    y = df["Churn"].map({"No": 0, "Yes": 1})

    if y.isna().any():
        raise ValueError("Unexpected values found in Churn column.")

    # Recreate exact 60/20/20 split from train.py
    X_dev, X_test, y_dev, y_test = train_test_split(
        X,
        y,
        test_size=0.20,
        random_state=42,
        stratify=y
    )

    X_train, X_val, y_train, y_val = train_test_split(
        X_dev,
        y_dev,
        test_size=0.25,
        random_state=42,
        stratify=y_dev
    )

    # Final test predictions
    y_pred = model.predict(X_test)
    y_prob = model.predict_proba(X_test)[:, 1]

    # Calculate test metrics
    cm = confusion_matrix(y_test, y_pred)

    metrics = {
        "dataset_id": dataset_id,
        "training_run_id": training_run_id,
        "model_name": model_info["model_name"],
        "test_rows": len(X_test),
        "accuracy": float(accuracy_score(y_test, y_pred)),
        "precision": float(
            precision_score(y_test, y_pred, zero_division=0)
        ),
        "recall": float(
            recall_score(y_test, y_pred, zero_division=0)
        ),
        "f1_score": float(
            f1_score(y_test, y_pred, zero_division=0)
        ),
        "roc_auc": float(roc_auc_score(y_test, y_prob)),
        "confusion_matrix": cm.tolist()
    }

    metrics["classification_report"] = classification_report(
        y_test,
        y_pred,
        output_dict=True,
        zero_division=0
    )

    # Save evaluation report
    output_path = OUTPUT_DIR / "evaluation_report.json"

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(metrics, file, indent=4)

    # Automatically register generated JSON report
    register_generated_report(
        dataset_id,
        "Model Evaluation Report",
        "json",
        output_path
    )

    # Update final test metrics in PostgreSQL
    with engine.begin() as connection:
        result = connection.execute(
            text("""
                UPDATE model_training_runs
                SET
                    accuracy = :accuracy,
                    precision_score = :precision,
                    recall_score = :recall,
                    f1_score = :f1_score,
                    roc_auc = :roc_auc,
                    confusion_matrix = CAST(:confusion_matrix AS JSONB)
                WHERE id = :training_run_id
                  AND dataset_id = :dataset_id
            """),
            {
                "accuracy": metrics["accuracy"],
                "precision": metrics["precision"],
                "recall": metrics["recall"],
                "f1_score": metrics["f1_score"],
                "roc_auc": metrics["roc_auc"],
                "confusion_matrix": json.dumps(
                    metrics["confusion_matrix"]
                ),
                "training_run_id": training_run_id,
                "dataset_id": dataset_id
            }
        )

        if result.rowcount != 1:
            raise RuntimeError(
                "Could not update training evaluation in database."
            )

    # Display results
    print("\nMODEL EVALUATION")
    print("--------------------------")
    print("Model:", metrics["model_name"])
    print("Test rows:", metrics["test_rows"])

    print("Accuracy:", round(metrics["accuracy"], 4))
    print("Precision:", round(metrics["precision"], 4))
    print("Recall:", round(metrics["recall"], 4))
    print("F1 Score:", round(metrics["f1_score"], 4))
    print("ROC-AUC:", round(metrics["roc_auc"], 4))

    print("\nConfusion Matrix:")
    print(cm)

    print("\nClassification Report:")
    print(classification_report(
        y_test,
        y_pred,
        zero_division=0
    ))

    print("\nEvaluation report saved:", output_path)
    print("PostgreSQL training record updated successfully.")
    print("Evaluation completed!")


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Evaluate a dataset-specific churn model."
    )

    parser.add_argument("--dataset-id", required=True)
    parser.add_argument("--training-run-id", required=True)

    args = parser.parse_args()

    evaluate_model(args.dataset_id, args.training_run_id)
