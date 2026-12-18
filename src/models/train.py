
import argparse
import json
import joblib
import pandas as pd

from pathlib import Path
from sqlalchemy import text

from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score
)

from xgboost import XGBClassifier

from src.database import engine


BASE_DIR = Path(__file__).resolve().parents[2]
MODEL_BASE_DIR = BASE_DIR / "models"


def train_model(dataset_id):

    # 1. Fetch selected dataset from PostgreSQL
    with engine.connect() as connection:
        dataset = connection.execute(
            text("""
                SELECT id, name, cleaned_storage_path, status
                FROM datasets
                WHERE id = :dataset_id
            """),
            {"dataset_id": dataset_id}
        ).mappings().first()

    if not dataset:
        raise ValueError("Dataset ID not found in PostgreSQL.")

    if dataset["status"] != "ready":
        raise ValueError("Dataset is not ready for ML training.")

    if not dataset["cleaned_storage_path"]:
        raise ValueError("Cleaned dataset path is missing.")

    data_path = BASE_DIR / dataset["cleaned_storage_path"]

    if not data_path.exists():
        raise FileNotFoundError(f"Cleaned CSV not found: {data_path}")

    # Dataset-specific model directory
    MODEL_DIR = MODEL_BASE_DIR / "datasets" / str(dataset_id)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    # 2. Load cleaned dataset
    df = pd.read_csv(data_path)

    if "Churn" not in df.columns:
        raise ValueError(
            "Target column 'Churn' was not found. "
            "This training pipeline currently supports datasets "
            "with a Churn target column."
        )

    df["TotalCharges"] = pd.to_numeric(
        df["TotalCharges"], errors="coerce"
    ) if "TotalCharges" in df.columns else df.get("TotalCharges")

    df = df.dropna(subset=["Churn"]).copy()
    df = df.drop(columns=["customerID"], errors="ignore")

    X = df.drop(columns=["Churn"])
    y = df["Churn"].map({"No": 0, "Yes": 1})

    if y.isna().any():
        raise ValueError(
            "Churn column must contain only 'Yes' and 'No' values."
        )

    if y.nunique() != 2:
        raise ValueError("Churn target must contain both classes.")

    if y.value_counts().min() < 3:
        raise ValueError("Not enough samples in each churn class.")

    numeric_features = X.select_dtypes(
        include=["number"]
    ).columns.tolist()

    categorical_features = X.select_dtypes(
        exclude=["number"]
    ).columns.tolist()

    if not numeric_features and not categorical_features:
        raise ValueError("No usable input features found.")

    def create_preprocessor():

        numeric_pipeline = Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler())
        ])

        categorical_pipeline = Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore"))
        ])

        transformers = []

        if numeric_features:
            transformers.append(
                ("numeric", numeric_pipeline, numeric_features)
            )

        if categorical_features:
            transformers.append(
                ("categorical", categorical_pipeline, categorical_features)
            )

        return ColumnTransformer(transformers)

    # 3. Create training, validation and untouched test splits
    X_dev, X_test, y_dev, y_test = train_test_split(
        X, y,
        test_size=0.20,
        random_state=42,
        stratify=y
    )

    X_train, X_val, y_train, y_val = train_test_split(
        X_dev, y_dev,
        test_size=0.25,
        random_state=42,
        stratify=y_dev
    )

    print("\nDataset:", dataset["name"])
    print("Training rows:", len(X_train))
    print("Validation rows:", len(X_val))
    print("Test rows reserved:", len(X_test))

    # 4. Create PostgreSQL training run
    with engine.begin() as connection:
        run_id = connection.execute(
            text("""
                INSERT INTO model_training_runs (
                    dataset_id,
                    model_name,
                    algorithm,
                    training_status,
                    training_parameters,
                    started_at
                )
                VALUES (
                    :dataset_id,
                    'Model Comparison',
                    'Logistic Regression, Random Forest, XGBoost',
                    'running',
                    :parameters,
                    CURRENT_TIMESTAMP
                )
                RETURNING id
            """),
            {
                "dataset_id": dataset_id,
                "parameters": json.dumps({
                    "training_split": 0.60,
                    "validation_split": 0.20,
                    "test_split": 0.20,
                    "random_state": 42,
                    "selection_metric": "validation_f1_score"
                })
            }
        ).scalar_one()

    try:
        # 5. Train and compare models
        models = {
            "Logistic Regression": LogisticRegression(
                max_iter=1000,
                class_weight="balanced"
            ),

            "Random Forest": RandomForestClassifier(
                n_estimators=200,
                random_state=42,
                class_weight="balanced",
                n_jobs=-1
            ),

            "XGBoost": XGBClassifier(
                n_estimators=200,
                max_depth=5,
                learning_rate=0.05,
                eval_metric="logloss",
                random_state=42,
                n_jobs=-1
            )
        }

        best_f1 = -1
        best_model = None
        best_model_name = None
        best_metrics = None

        for name, classifier in models.items():

            pipeline = Pipeline([
                ("preprocessor", create_preprocessor()),
                ("classifier", classifier)
            ])

            pipeline.fit(X_train, y_train)
            predictions = pipeline.predict(X_val)

            metrics = {
                "accuracy": float(accuracy_score(y_val, predictions)),
                "precision": float(
                    precision_score(y_val, predictions, zero_division=0)
                ),
                "recall": float(
                    recall_score(y_val, predictions, zero_division=0)
                ),
                "f1_score": float(
                    f1_score(y_val, predictions, zero_division=0)
                )
            }

            print(f"\n{name}")
            for metric, value in metrics.items():
                print(f"{metric}: {value:.4f}")

            if metrics["f1_score"] > best_f1:
                best_f1 = metrics["f1_score"]
                best_model = pipeline
                best_model_name = name
                best_metrics = metrics

        # 6. Save dataset-specific model and information
        model_path = MODEL_DIR / "best_churn_model.pkl"
        info_path = MODEL_DIR / "model_info.json"
        info_pkl_path = MODEL_DIR / "model_info.pkl"

        joblib.dump(best_model, model_path)

        model_info = {
            "dataset_id": str(dataset_id),
            "training_run_id": str(run_id),
            "dataset_name": dataset["name"],
            "model_name": best_model_name,
            "selection_metric": "validation_f1_score",
            "validation_metrics": best_metrics,
            "training_rows": len(X_train),
            "validation_rows": len(X_val),
            "test_rows_reserved": len(X_test),
            "random_state": 42,
            "model_path": str(model_path)
        }

        joblib.dump(model_info, info_pkl_path)

        with info_path.open("w", encoding="utf-8") as file:
            json.dump(model_info, file, indent=4)

        # 7. Save selected model results in PostgreSQL
        with engine.begin() as connection:
            connection.execute(
                text("""
                    UPDATE model_training_runs
                    SET model_name = :model_name,
                        algorithm = :algorithm,
                        training_status = 'completed',
                        accuracy = :accuracy,
                        precision_score = :precision,
                        recall_score = :recall,
                        f1_score = :f1,
                        completed_at = CURRENT_TIMESTAMP
                    WHERE id = :run_id
                """),
                {
                    "model_name": best_model_name,
                    "algorithm": best_model_name,
                    "accuracy": best_metrics["accuracy"],
                    "precision": best_metrics["precision"],
                    "recall": best_metrics["recall"],
                    "f1": best_metrics["f1_score"],
                    "run_id": run_id
                }
            )

        print("\nBest Model:", best_model_name)
        print("Best Validation F1:", round(best_f1, 4))
        print("Training Run ID:", run_id)
        print("Model saved:", model_path)
        print("Final test data remains untouched for Step 5.")

        return model_info

    except Exception as error:
        with engine.begin() as connection:
            connection.execute(
                text("""
                    UPDATE model_training_runs
                    SET training_status = 'failed',
                        error_message = :error,
                        completed_at = CURRENT_TIMESTAMP
                    WHERE id = :run_id
                """),
                {
                    "error": str(error),
                    "run_id": run_id
                }
            )
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dataset-id",
        required=True,
        help="PostgreSQL dataset UUID"
    )

    args = parser.parse_args()
    train_model(args.dataset_id)
