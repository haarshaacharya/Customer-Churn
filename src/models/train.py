from __future__ import annotations

import argparse
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sqlalchemy.orm import Session
from xgboost import XGBClassifier

from src.database import SessionLocal
from src.db_models.dataset import Dataset
from src.db_models.model_training_run import ModelTrainingRun
from src.models.evaluate import (
    _upsert_model_evaluation,
    compute_classification_metrics,
    evaluate_models_service,
)
from src.models.ml_utils import build_feature_matrix, encode_binary_target, resolve_dataset_columns

BASE_DIR = Path(__file__).resolve().parents[2]
MODEL_BASE_DIR = BASE_DIR / "models"


def _build_preprocessor(numeric_features: list[str], categorical_features: list[str]) -> ColumnTransformer:
    transformers: list[tuple[str, Pipeline, list[str]]] = []
    if numeric_features:
        numeric_pipeline = Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ])
        transformers.append(("numeric", numeric_pipeline, numeric_features))

    if categorical_features:
        categorical_pipeline = Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore")),
        ])
        transformers.append(("categorical", categorical_pipeline, categorical_features))

    return ColumnTransformer(transformers)


def _extract_feature_schema(X_train: pd.DataFrame, numeric_features: list[str], categorical_features: list[str]) -> list[dict[str, Any]]:
    schema: list[dict[str, Any]] = []
    for col in X_train.columns:
        if col in numeric_features:
            s = pd.to_numeric(X_train[col], errors="coerce").dropna()
            schema.append({
                "name": col,
                "type": "numeric",
                "min": round(float(s.min()), 2) if len(s) else 0.0,
                "max": round(float(s.max()), 2) if len(s) else 100.0,
                "median": round(float(s.median()), 2) if len(s) else 0.0,
            })
        elif col in categorical_features:
            opts = sorted([str(v) for v in X_train[col].dropna().unique().tolist()])[:30]
            schema.append({
                "name": col,
                "type": "categorical",
                "options": opts,
            })
    return schema


def train_models_service(
    db: Session,
    dataset_id: str | uuid.UUID,
    *,
    user_id: uuid.UUID | None = None,
    training_run_id: str | uuid.UUID | None = None,
    id_column: str | None = None,
    target_column: str | None = None,
    revenue_column: str | None = None,
) -> dict[str, Any]:
    ds_uuid = uuid.UUID(str(dataset_id))
    dataset = db.query(Dataset).filter(Dataset.id == ds_uuid).first()
    if not dataset:
        raise ValueError("Dataset ID not found in PostgreSQL.")
    if dataset.status != "ready":
        raise ValueError("Dataset is not ready for ML training.")
    if not dataset.cleaned_storage_path:
        raise ValueError("Cleaned dataset path is missing.")

    data_path = Path(dataset.cleaned_storage_path)
    if not data_path.is_absolute():
        data_path = BASE_DIR / data_path
    if not data_path.exists():
        raise FileNotFoundError(f"Cleaned CSV not found: {data_path}")

    df = pd.read_csv(data_path)
    resolved_id, resolved_target, resolved_rev = resolve_dataset_columns(
        df,
        id_column=id_column,
        target_column=target_column,
        revenue_column=revenue_column,
    )
    if not resolved_target or resolved_target not in df.columns:
        raise ValueError(
            "Target churn column was not found. Training requires a labelled historical dataset."
        )

    df = df.dropna(subset=[resolved_target]).copy()
    if len(df) < 15:
        raise ValueError("At least 15 labelled rows are required to train and evaluate models.")

    X = build_feature_matrix(df, id_column=resolved_id, target_column=resolved_target)
    y = encode_binary_target(df[resolved_target])

    if y.nunique() != 2:
        raise ValueError("Target column must contain both churn (1) and non-churn (0) classes.")
    if int(y.value_counts().min()) < 3:
        raise ValueError("Each churn class must have at least 3 samples for stratified splitting.")

    numeric_features = X.select_dtypes(include=["number"]).columns.tolist()
    categorical_features = X.select_dtypes(exclude=["number"]).columns.tolist()
    if not numeric_features and not categorical_features:
        raise ValueError("No usable input features found.")

    # Stratified 60/20/20 split (fallback safely if very small dataset)
    X_dev, X_test, y_dev, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y
    )
    X_train, X_val, y_train, y_val = train_test_split(
        X_dev, y_dev, test_size=0.25, random_state=42, stratify=y_dev
    )

    if training_run_id:
        run = db.query(ModelTrainingRun).filter(ModelTrainingRun.id == uuid.UUID(str(training_run_id))).one()
        run.training_status = "running"
    else:
        run = ModelTrainingRun(
            id=uuid.uuid4(),
            dataset_id=ds_uuid,
            created_by=user_id,
            model_name="Model Comparison",
            algorithm="Logistic Regression, Random Forest, XGBoost",
            training_status="running",
            training_parameters={},
        )
        db.add(run)
    db.commit()
    db.refresh(run)

    run_dir = MODEL_BASE_DIR / "datasets" / str(ds_uuid) / str(run.id)
    cand_dir = run_dir / "candidates"
    cand_dir.mkdir(parents=True, exist_ok=True)
    legacy_dir = MODEL_BASE_DIR / "datasets" / str(ds_uuid)
    legacy_dir.mkdir(parents=True, exist_ok=True)

    try:
        # Compute XGBoost class imbalance ratio strictly on training split
        pos_count = int((y_train == 1).sum())
        neg_count = int((y_train == 0).sum())
        scale_pos_weight = float(neg_count / max(pos_count, 1))

        models = {
            "Logistic Regression": LogisticRegression(
                max_iter=1000,
                class_weight="balanced",
                random_state=42,
            ),
            "Random Forest": RandomForestClassifier(
                n_estimators=200,
                random_state=42,
                class_weight="balanced",
                n_jobs=-1,
            ),
            "XGBoost": XGBClassifier(
                n_estimators=200,
                max_depth=5,
                learning_rate=0.05,
                eval_metric="logloss",
                scale_pos_weight=scale_pos_weight,
                random_state=42,
                n_jobs=-1,
            ),
        }

        best_score = -1.0
        best_model: Pipeline | None = None
        best_model_name = ""
        best_val_metrics: dict[str, Any] = {}
        validation_summary: dict[str, Any] = {}

        for name, classifier in models.items():
            pipeline = Pipeline([
                ("preprocessor", _build_preprocessor(numeric_features, categorical_features)),
                ("classifier", classifier),
            ])
            pipeline.fit(X_train, y_train)
            val_pred = pipeline.predict(X_val)
            val_prob = pipeline.predict_proba(X_val)[:, 1]
            val_metrics = compute_classification_metrics(y_val, val_pred, val_prob)

            _upsert_model_evaluation(
                db,
                training_run_id=run.id,
                model_name=name,
                evaluation_type="validation",
                metrics=val_metrics,
            )

            validation_summary[name] = {
                k: val_metrics[k]
                for k in ("accuracy", "precision", "recall", "f1_score", "roc_auc")
            }

            slug = name.lower().replace(" ", "_")
            cand_pkl = cand_dir / f"{slug}.pkl"
            joblib.dump(pipeline, cand_pkl)
            cand_pkl.with_suffix(".json").write_text(
                json.dumps({"model_name": name}), encoding="utf-8"
            )

            rank_score = val_metrics["f1_score"]
            if rank_score > best_score:
                best_score = rank_score
                best_model = pipeline
                best_model_name = name
                best_val_metrics = val_metrics

        assert best_model is not None

        # Persist split indices and best model artifact
        split_file = run_dir / "split_indices.json"
        split_file.write_text(
            json.dumps({
                "train_indices": X_train.index.tolist(),
                "val_indices": X_val.index.tolist(),
                "test_indices": X_test.index.tolist(),
                "id_column": resolved_id,
                "target_column": resolved_target,
                "revenue_column": resolved_rev,
                "feature_columns": X.columns.tolist(),
            }),
            encoding="utf-8",
        )

        model_path = run_dir / "best_churn_model.pkl"
        joblib.dump(best_model, model_path)
        joblib.dump(best_model, legacy_dir / "best_churn_model.pkl")

        model_rel_path = model_path.relative_to(BASE_DIR).as_posix()
        feature_schema = _extract_feature_schema(X_train, numeric_features, categorical_features)

        run.model_name = best_model_name
        run.algorithm = best_model_name
        run.training_rows = len(X_train)
        run.validation_rows = len(X_val)
        run.test_rows = len(X_test)
        run.model_file_path = model_rel_path
        run.training_parameters = {
            "training_split": 0.60,
            "validation_split": 0.20,
            "test_split": 0.20,
            "random_state": 42,
            "selection_metric": "validation_f1_score",
            "scale_pos_weight_xgb": round(scale_pos_weight, 4),
            "id_column": resolved_id,
            "target_column": resolved_target,
            "revenue_column": resolved_rev,
            "feature_columns": X.columns.tolist(),
            "feature_schema": feature_schema,
            "validation_comparison": validation_summary,
        }
        run.training_status = "completed"
        run.completed_at = datetime.now(timezone.utc)
        db.commit()

        # Run genuine held-out test evaluation & persist into model_evaluations + model_training_runs
        eval_report = evaluate_models_service(db, ds_uuid, run.id)

        model_info = {
            "dataset_id": str(ds_uuid),
            "training_run_id": str(run.id),
            "dataset_name": dataset.name,
            "model_name": best_model_name,
            "selection_metric": "validation_f1_score",
            "validation_metrics": validation_summary.get(best_model_name, best_val_metrics),
            "test_metrics": {
                k: eval_report[k]
                for k in ("accuracy", "precision", "recall", "f1_score", "roc_auc", "confusion_matrix")
            },
            "training_rows": len(X_train),
            "validation_rows": len(X_val),
            "test_rows_reserved": len(X_test),
            "random_state": 42,
            "model_path": model_rel_path,
        }
        (run_dir / "model_info.json").write_text(json.dumps(model_info, indent=4), encoding="utf-8")
        (legacy_dir / "model_info.json").write_text(json.dumps(model_info, indent=4), encoding="utf-8")
        joblib.dump(model_info, run_dir / "model_info.pkl")
        joblib.dump(model_info, legacy_dir / "model_info.pkl")

        return model_info

    except Exception as error:
        run.training_status = "failed"
        run.error_message = str(error)[:2000]
        run.completed_at = datetime.now(timezone.utc)
        db.commit()
        raise


def train_model(dataset_id: str) -> dict[str, Any]:
    with SessionLocal() as db:
        return train_models_service(db, dataset_id)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset-id", required=True, help="PostgreSQL dataset UUID")
    args = parser.parse_args()
    info = train_model(args.dataset_id)
    print(json.dumps(info, indent=4))
