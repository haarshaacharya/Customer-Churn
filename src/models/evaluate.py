from __future__ import annotations

import argparse
import json
import uuid
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sqlalchemy.orm import Session

from src.database import SessionLocal
from src.db_models.dataset import Dataset
from src.db_models.model_evaluation import ModelEvaluation
from src.db_models.model_training_run import ModelTrainingRun
from src.models.ml_utils import build_feature_matrix, encode_binary_target, resolve_dataset_columns
from src.models.report_registry import register_generated_report

BASE_DIR = Path(__file__).resolve().parents[2]


def compute_classification_metrics(
    y_true: pd.Series,
    y_pred: Any,
    y_prob: Any,
) -> dict[str, Any]:
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    roc_auc: float | None = None
    if len(set(y_true.tolist())) >= 2:
        try:
            roc_auc = float(roc_auc_score(y_true, y_prob))
        except ValueError:
            roc_auc = None

    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1_score": float(f1_score(y_true, y_pred, zero_division=0)),
        "roc_auc": roc_auc,
        "confusion_matrix": cm.tolist(),
        "classification_report": classification_report(
            y_true,
            y_pred,
            labels=[0, 1],
            output_dict=True,
            zero_division=0,
        ),
        "sample_count": int(len(y_true)),
    }


def _upsert_model_evaluation(
    db: Session,
    *,
    training_run_id: uuid.UUID,
    model_name: str,
    evaluation_type: str,
    metrics: dict[str, Any],
) -> ModelEvaluation:
    existing = (
        db.query(ModelEvaluation)
        .filter(
            ModelEvaluation.training_run_id == training_run_id,
            ModelEvaluation.model_name == model_name,
            ModelEvaluation.evaluation_type == evaluation_type,
        )
        .first()
    )
    if existing:
        existing.accuracy = metrics["accuracy"]
        existing.precision_score = metrics["precision"]
        existing.recall_score = metrics["recall"]
        existing.f1_score = metrics["f1_score"]
        existing.roc_auc = metrics["roc_auc"]
        existing.confusion_matrix = metrics["confusion_matrix"]
        existing.classification_report = metrics["classification_report"]
        existing.sample_count = metrics["sample_count"]
        return existing

    row = ModelEvaluation(
        training_run_id=training_run_id,
        model_name=model_name,
        evaluation_type=evaluation_type,
        accuracy=metrics["accuracy"],
        precision_score=metrics["precision"],
        recall_score=metrics["recall"],
        f1_score=metrics["f1_score"],
        roc_auc=metrics["roc_auc"],
        confusion_matrix=metrics["confusion_matrix"],
        classification_report=metrics["classification_report"],
        sample_count=metrics["sample_count"],
    )
    db.add(row)
    return row


def evaluate_models_service(
    db: Session,
    dataset_id: str | uuid.UUID,
    training_run_id: str | uuid.UUID,
) -> dict[str, Any]:
    ds_uuid = uuid.UUID(str(dataset_id))
    run_uuid = uuid.UUID(str(training_run_id))

    dataset = db.query(Dataset).filter(Dataset.id == ds_uuid).first()
    if not dataset or not dataset.cleaned_storage_path:
        raise ValueError("Dataset or cleaned dataset path not found.")

    training_run = db.query(ModelTrainingRun).filter(ModelTrainingRun.id == run_uuid).first()
    if not training_run:
        raise ValueError("Training run not found.")
    if training_run.dataset_id != ds_uuid:
        raise ValueError("Training run does not belong to this dataset.")

    data_path = Path(dataset.cleaned_storage_path)
    if not data_path.is_absolute():
        data_path = BASE_DIR / data_path
    if not data_path.exists():
        raise FileNotFoundError(f"Cleaned dataset file not found: {data_path}")

    run_dir = BASE_DIR / "models" / "datasets" / str(ds_uuid) / str(run_uuid)
    legacy_dir = BASE_DIR / "models" / "datasets" / str(ds_uuid)

    model_path = (
        BASE_DIR / training_run.model_file_path
        if training_run.model_file_path and not Path(training_run.model_file_path).is_absolute()
        else Path(training_run.model_file_path)
        if training_run.model_file_path
        else (run_dir / "best_churn_model.pkl" if (run_dir / "best_churn_model.pkl").exists() else legacy_dir / "best_churn_model.pkl")
    )
    if not model_path.exists():
        raise FileNotFoundError(f"Trained model not found: {model_path}")

    df = pd.read_csv(data_path)
    params = training_run.training_parameters or {}
    id_col, target_col, _ = resolve_dataset_columns(
        df,
        id_column=params.get("id_column"),
        target_column=params.get("target_column"),
        revenue_column=params.get("revenue_column"),
    )
    if not target_col or target_col not in df.columns:
        raise ValueError("Target column missing from cleaned dataset; cannot evaluate.")

    df = df.dropna(subset=[target_col]).copy()
    X = build_feature_matrix(df, id_column=id_col, target_column=target_col)
    y = encode_binary_target(df[target_col])

    split_path = run_dir / "split_indices.json"
    if split_path.exists():
        split_data = json.loads(split_path.read_text(encoding="utf-8"))
        test_idx = split_data["test_indices"]
        X_test = X.loc[test_idx]
        y_test = y.loc[test_idx]
    else:
        _, X_test, _, y_test = train_test_split(X, y, test_size=0.20, random_state=42, stratify=y)

    best_model = joblib.load(model_path)
    y_pred = best_model.predict(X_test)
    y_prob = best_model.predict_proba(X_test)[:, 1]
    best_metrics = compute_classification_metrics(y_test, y_pred, y_prob)

    # Evaluate all candidate models if saved
    candidate_dir = run_dir / "candidates"
    all_test_results: dict[str, dict[str, Any]] = {}
    if candidate_dir.exists():
        for cand_file in sorted(candidate_dir.glob("*.pkl")):
            cand_meta_file = cand_file.with_suffix(".json")
            cand_name = (
                json.loads(cand_meta_file.read_text(encoding="utf-8"))["model_name"]
                if cand_meta_file.exists()
                else cand_file.stem.replace("_", " ").title()
            )
            cand_pipe = joblib.load(cand_file)
            c_pred = cand_pipe.predict(X_test)
            c_prob = cand_pipe.predict_proba(X_test)[:, 1]
            c_metrics = compute_classification_metrics(y_test, c_pred, c_prob)
            all_test_results[cand_name] = c_metrics
            _upsert_model_evaluation(
                db,
                training_run_id=run_uuid,
                model_name=cand_name,
                evaluation_type="test",
                metrics=c_metrics,
            )
    else:
        _upsert_model_evaluation(
            db,
            training_run_id=run_uuid,
            model_name=training_run.model_name,
            evaluation_type="test",
            metrics=best_metrics,
        )
        all_test_results[training_run.model_name] = best_metrics

    training_run.accuracy = best_metrics["accuracy"]
    training_run.precision_score = best_metrics["precision"]
    training_run.recall_score = best_metrics["recall"]
    training_run.f1_score = best_metrics["f1_score"]
    training_run.roc_auc = best_metrics["roc_auc"]
    training_run.confusion_matrix = best_metrics["confusion_matrix"]
    training_run.test_rows = len(X_test)

    output_dir = BASE_DIR / "data" / "processed" / str(ds_uuid)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"evaluation_report_{run_uuid}.json"

    report_payload = {
        "dataset_id": str(ds_uuid),
        "training_run_id": str(run_uuid),
        "model_name": training_run.model_name,
        "test_rows": len(X_test),
        "accuracy": best_metrics["accuracy"],
        "precision": best_metrics["precision"],
        "recall": best_metrics["recall"],
        "f1_score": best_metrics["f1_score"],
        "roc_auc": best_metrics["roc_auc"],
        "confusion_matrix": best_metrics["confusion_matrix"],
        "classification_report": best_metrics["classification_report"],
        "all_models_test_comparison": {
            k: {m: v[m] for m in ("accuracy", "precision", "recall", "f1_score", "roc_auc", "confusion_matrix")}
            for k, v in all_test_results.items()
        },
    }
    output_path.write_text(json.dumps(report_payload, indent=4), encoding="utf-8")

    # Maintain legacy evaluation_report.json path as well
    (output_dir / "evaluation_report.json").write_text(json.dumps(report_payload, indent=4), encoding="utf-8")

    register_generated_report(
        ds_uuid,
        f"Model Evaluation Report ({training_run.model_name})",
        "json",
        output_path,
        db=db,
    )
    db.commit()
    return report_payload


def compute_ai_grade(f1: float | None, roc_auc: float | None) -> tuple[str, str]:
    score = roc_auc if roc_auc is not None else (f1 or 0.0)
    if score >= 0.85:
        return "A", "Strong predictive separation on held-out test customers."
    if score >= 0.78:
        return "B", "Good predictive performance suitable for prioritized retention outreach."
    if score >= 0.70:
        return "C", "Moderate predictive reliability; review false positives before large offers."
    return "D", "Limited predictive signal; collect richer customer behavior features."


def build_ai_report_card(db: Session, training_run_id: str | uuid.UUID) -> dict[str, Any]:
    run_uuid = uuid.UUID(str(training_run_id))
    run = db.query(ModelTrainingRun).filter(ModelTrainingRun.id == run_uuid).first()
    if not run:
        raise ValueError("Training run not found")

    evals = (
        db.query(ModelEvaluation)
        .filter(ModelEvaluation.training_run_id == run_uuid)
        .order_by(ModelEvaluation.evaluation_type, ModelEvaluation.f1_score.desc())
        .all()
    )

    grade, summary = compute_ai_grade(run.f1_score, run.roc_auc)
    return {
        "training_run_id": str(run.id),
        "dataset_id": str(run.dataset_id),
        "selected_model": run.model_name,
        "training_status": run.training_status,
        "grade": grade,
        "reliability_summary": summary,
        "splits": {
            "training_rows": run.training_rows,
            "validation_rows": run.validation_rows,
            "test_rows": run.test_rows,
        },
        "test_metrics": {
            "accuracy": run.accuracy,
            "precision": run.precision_score,
            "recall": run.recall_score,
            "f1_score": run.f1_score,
            "roc_auc": run.roc_auc,
            "confusion_matrix": run.confusion_matrix,
        },
        "model_comparisons": [
            {
                "model_name": e.model_name,
                "evaluation_type": e.evaluation_type,
                "accuracy": e.accuracy,
                "precision": e.precision_score,
                "recall": e.recall_score,
                "f1_score": e.f1_score,
                "roc_auc": e.roc_auc,
                "confusion_matrix": e.confusion_matrix,
                "sample_count": e.sample_count,
            }
            for e in evals
        ],
    }


def evaluate_model(dataset_id: str, training_run_id: str) -> dict[str, Any]:
    with SessionLocal() as db:
        return evaluate_models_service(db, dataset_id, training_run_id)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate a dataset-specific churn model.")
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument("--training-run-id", required=True)
    args = parser.parse_args()
    result = evaluate_model(args.dataset_id, args.training_run_id)
    print(json.dumps({k: v for k, v in result.items() if k != "classification_report"}, indent=4))
