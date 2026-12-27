from __future__ import annotations

import argparse
import json
import uuid
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from src.database import SessionLocal
from src.db_models.dataset import Dataset
from src.db_models.model_prediction import ModelPrediction
from src.db_models.model_training_run import ModelTrainingRun
from src.db_models.retention_tracking import RetentionTracking
from src.db_models.shap_explanation import ShapExplanation
from src.models.ml_utils import (
    build_feature_matrix,
    create_shap_explainer,
    extract_shap_matrix,
    get_risk_level,
    readable_feature_name,
    resolve_dataset_columns,
)
from src.models.playbooks import generate_customer_playbooks
from src.models.report_registry import register_generated_report

BASE_DIR = Path(__file__).resolve().parents[2]


def _serialize_row_features(row: pd.Series) -> dict[str, Any]:
    clean: dict[str, Any] = {}
    for k, v in row.items():
        if pd.isna(v):
            clean[str(k)] = None
        elif isinstance(v, (np.integer,)):
            clean[str(k)] = int(v)
        elif isinstance(v, (np.floating,)):
            clean[str(k)] = float(v)
        elif isinstance(v, (np.bool_,)):
            clean[str(k)] = bool(v)
        else:
            clean[str(k)] = v
    return clean


def run_predictions_and_shap_service(
    db: Session,
    dataset_id: str | uuid.UUID,
    training_run_id: str | uuid.UUID,
    *,
    scoring_dataset_id: str | uuid.UUID | None = None,
) -> dict[str, Any]:
    """
    Generate churn predictions, revenue-at-risk rankings, global & individual SHAP
    explanations (supporting Linear, Random Forest, and XGBoost), and automatically
    seed/update idempotent retention_tracking rows.
    """
    train_ds_uuid = uuid.UUID(str(dataset_id))
    run_uuid = uuid.UUID(str(training_run_id))
    target_ds_uuid = uuid.UUID(str(scoring_dataset_id)) if scoring_dataset_id else train_ds_uuid

    train_dataset = db.query(Dataset).filter(Dataset.id == train_ds_uuid).first()
    scoring_dataset = db.query(Dataset).filter(Dataset.id == target_ds_uuid).first()
    training_run = db.query(ModelTrainingRun).filter(ModelTrainingRun.id == run_uuid).first()

    if not train_dataset or not scoring_dataset:
        raise ValueError("Dataset not found.")
    if not training_run:
        raise ValueError("Training run not found.")
    if training_run.dataset_id != train_ds_uuid:
        raise ValueError("Training run does not belong to this dataset.")
    if training_run.training_status != "completed":
        raise ValueError("Model training is not completed.")
    if not scoring_dataset.cleaned_storage_path:
        raise ValueError("Cleaned dataset path is missing.")

    data_path = Path(scoring_dataset.cleaned_storage_path)
    if not data_path.is_absolute():
        data_path = BASE_DIR / data_path
    if not data_path.exists():
        raise FileNotFoundError(f"Cleaned dataset not found: {data_path}")

    run_dir = BASE_DIR / "models" / "datasets" / str(train_ds_uuid) / str(run_uuid)
    legacy_dir = BASE_DIR / "models" / "datasets" / str(train_ds_uuid)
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
    params = dict(training_run.training_parameters or {})
    id_col, target_col, rev_col = resolve_dataset_columns(
        df,
        id_column=params.get("id_column"),
        target_column=params.get("target_column"),
        revenue_column=params.get("revenue_column"),
    )

    if id_col and id_col in df.columns:
        customer_ids = df[id_col].fillna("unknown").astype(str).tolist()
    else:
        customer_ids = [f"customer_{i + 1}" for i in range(len(df))]

    # Ensure unique customer_id per row even if raw data contained duplicate IDs
    seen_ids: dict[str, int] = {}
    unique_customer_ids: list[str] = []
    for cid in customer_ids:
        if cid in seen_ids:
            seen_ids[cid] += 1
            unique_customer_ids.append(f"{cid}__dup{seen_ids[cid]}")
        else:
            seen_ids[cid] = 0
            unique_customer_ids.append(cid)

    expected_features: list[str] = params.get("feature_columns") or []
    X = build_feature_matrix(df, id_column=id_col, target_column=target_col)
    if expected_features:
        missing_feats = [c for c in expected_features if c not in X.columns]
        if missing_feats:
            raise ValueError(f"Scoring dataset is missing required model features: {missing_feats}")
        X = X[expected_features]

    has_revenue_col = bool(rev_col and rev_col in df.columns)
    if has_revenue_col and rev_col:
        revenue_series = pd.to_numeric(df[rev_col], errors="coerce").fillna(0.0).clip(lower=0.0)
    else:
        revenue_series = pd.Series([0.0] * len(df), index=df.index)

    model = joblib.load(model_path)
    preprocessor = model.named_steps["preprocessor"]
    classifier = model.named_steps["classifier"]

    # Build SHAP background strictly from training split when available
    split_path = run_dir / "split_indices.json"
    if train_dataset.cleaned_storage_path and split_path.exists():
        train_path = Path(train_dataset.cleaned_storage_path)
        if not train_path.is_absolute():
            train_path = BASE_DIR / train_path
        train_df = pd.read_csv(train_path)
        split_data = json.loads(split_path.read_text(encoding="utf-8"))
        train_idx = [i for i in split_data.get("train_indices", []) if i in train_df.index]
        X_bg_raw = build_feature_matrix(
            train_df.loc[train_idx] if train_idx else train_df,
            id_column=split_data.get("id_column"),
            target_column=split_data.get("target_column"),
        )
        if expected_features:
            X_bg_raw = X_bg_raw[expected_features]
    else:
        X_bg_raw = X

    X_bg_proc = preprocessor.transform(X_bg_raw.iloc[: min(100, len(X_bg_raw))])
    if hasattr(X_bg_proc, "toarray"):
        X_bg_proc = X_bg_proc.toarray()

    feature_names = preprocessor.get_feature_names_out()
    explainer, base_value = create_shap_explainer(classifier, X_bg_proc)

    probabilities = model.predict_proba(X)[:, 1]
    predictions = model.predict(X)

    X_processed = preprocessor.transform(X)
    shap_abs_sum = np.zeros(len(feature_names), dtype=float)
    total_samples = len(df)

    prediction_rows: list[dict[str, Any]] = []
    shap_records: list[dict[str, Any]] = []

    for start in range(0, total_samples, 256):
        end = min(start + 256, total_samples)
        batch = X_processed[start:end]
        if hasattr(batch, "toarray"):
            batch = batch.toarray()

        shap_matrix = extract_shap_matrix(explainer, batch)
        shap_abs_sum += np.abs(shap_matrix).sum(axis=0)

        for offset, values in enumerate(shap_matrix):
            idx = start + offset
            prob = float(probabilities[idx])
            risk_level = get_risk_level(prob)
            monthly_charges = round(float(revenue_series.iloc[idx]), 2)
            revenue_at_risk = round(monthly_charges * prob, 2)
            actual_churn = str(df[target_col].iloc[idx]) if (target_col and target_col in df.columns and pd.notna(df[target_col].iloc[idx])) else None

            pairs = list(zip(feature_names, values))
            pairs_sorted = sorted(pairs, key=lambda item: abs(float(item[1])), reverse=True)
            top_reasons = [
                {
                    "feature": readable_feature_name(str(fname)),
                    "raw_feature": str(fname),
                    "shap_value": round(float(sval), 6),
                    "effect": "increases churn risk" if float(sval) > 0 else "reduces churn risk",
                }
                for fname, sval in pairs_sorted[:6]
            ]

            positive_drivers = [r for r in top_reasons if r["shap_value"] > 0]
            negative_drivers = [r for r in top_reasons if r["shap_value"] < 0]

            if positive_drivers and negative_drivers:
                explanation_text = (
                    "Primary risk drivers: "
                    + ", ".join(r["feature"] for r in positive_drivers[:3])
                    + ". Protective factors: "
                    + ", ".join(r["feature"] for r in negative_drivers[:2])
                    + "."
                )
            elif positive_drivers:
                explanation_text = (
                    "Factors increasing this customer's churn risk include: "
                    + ", ".join(r["feature"] for r in positive_drivers[:3])
                    + "."
                )
            else:
                explanation_text = (
                    "Protective factors currently outweigh churn risk drivers "
                    f"(led by {negative_drivers[0]['feature']})." if negative_drivers else
                    "No dominant SHAP risk drivers detected."
                )

            feat_snapshot = _serialize_row_features(X.iloc[idx])
            playbooks = generate_customer_playbooks(
                customer_features=feat_snapshot,
                shap_drivers=top_reasons,
                risk_level=risk_level,
                monthly_charges=monthly_charges,
            )

            cid = unique_customer_ids[idx]
            pred_expl = {
                "churn_probability": round(prob, 6),
                "risk_level": risk_level,
                "monthly_charges": monthly_charges,
                "expected_revenue_at_risk": revenue_at_risk,
                "actual_churn": actual_churn,
                "top_reasons": top_reasons,
                "positive_drivers": positive_drivers,
                "negative_drivers": negative_drivers,
                "customer_features": feat_snapshot,
                "playbooks": playbooks,
                "scored_dataset_id": str(target_ds_uuid),
            }

            prediction_rows.append({
                "customer_id": cid,
                "churn_probability": prob,
                "risk_level": risk_level,
                "predicted_churn": bool(predictions[idx]),
                "monthly_charges": monthly_charges,
                "expected_revenue_at_risk": revenue_at_risk,
                "actual_churn": actual_churn,
                "prediction_explanation": pred_expl,
            })
            shap_records.append({
                "customer_id": cid,
                "base_value": base_value,
                "feature_importance": top_reasons,
                "explanation_text": explanation_text,
            })

    # Aggregate global SHAP across ALL scored samples (aggregated by readable feature name)
    mean_abs_shap = shap_abs_sum / max(total_samples, 1)
    grouped_global: dict[str, float] = {}
    for fname, val in zip(feature_names, mean_abs_shap):
        label = readable_feature_name(str(fname))
        grouped_global[label] = grouped_global.get(label, 0.0) + float(val)

    global_importance = sorted(
        [{"feature": k, "mean_absolute_shap": round(v, 6)} for k, v in grouped_global.items()],
        key=lambda item: item["mean_absolute_shap"],
        reverse=True,
    )

    # Persist output artifacts
    output_dir = BASE_DIR / "data" / "processed" / str(target_ds_uuid)
    output_dir.mkdir(parents=True, exist_ok=True)

    prediction_path = output_dir / f"all_customer_predictions_{run_uuid}.csv"
    pd.DataFrame([
        {
            "customer_id": r["customer_id"],
            "churn_probability": round(r["churn_probability"], 6),
            "risk_level": r["risk_level"],
            "predicted_churn": r["predicted_churn"],
            "monthly_charges": r["monthly_charges"],
            "expected_revenue_at_risk": r["expected_revenue_at_risk"],
            "actual_churn": r["actual_churn"],
        }
        for r in prediction_rows
    ]).to_csv(prediction_path, index=False)

    shap_path = output_dir / f"all_customer_shap_explanations_{run_uuid}.csv"
    pd.DataFrame([
        {
            "customer_id": s["customer_id"],
            "explanation": s["explanation_text"],
            "top_reasons": json.dumps(s["feature_importance"]),
        }
        for s in shap_records
    ]).to_csv(shap_path, index=False)

    global_shap_path = output_dir / f"shap_feature_importance_{run_uuid}.csv"
    pd.DataFrame(global_importance).to_csv(global_shap_path, index=False)

    global_shap_json_path = output_dir / f"global_shap_importance_{run_uuid}.json"
    global_shap_json_path.write_text(json.dumps(global_importance, indent=4), encoding="utf-8")

    # Save global SHAP into training_run parameters for fast API access
    params["global_shap"] = global_importance[:20]
    params["has_revenue_column"] = has_revenue_col
    training_run.training_parameters = params

    # Bulk upsert predictions, SHAP explanations, and retention tracking records in 500-row batches
    batch_size = 500
    for start in range(0, len(prediction_rows), batch_size):
        pred_batch = prediction_rows[start: start + batch_size]
        shap_batch = shap_records[start: start + batch_size]

        pred_values = [
            {
                "training_run_id": run_uuid,
                "customer_id": p["customer_id"],
                "churn_probability": p["churn_probability"],
                "risk_level": p["risk_level"],
                "predicted_churn": p["predicted_churn"],
                "prediction_explanation": p["prediction_explanation"],
            }
            for p in pred_batch
        ]
        pred_stmt = pg_insert(ModelPrediction).values(pred_values)
        pred_stmt = pred_stmt.on_conflict_do_update(
            constraint="uq_model_predictions_training_run_customer",
            set_={
                "churn_probability": pred_stmt.excluded.churn_probability,
                "risk_level": pred_stmt.excluded.risk_level,
                "predicted_churn": pred_stmt.excluded.predicted_churn,
                "prediction_explanation": pred_stmt.excluded.prediction_explanation,
            },
        ).returning(ModelPrediction.id, ModelPrediction.customer_id)

        returned_rows = db.execute(pred_stmt).all()
        id_by_customer = {cust_id: pred_id for pred_id, cust_id in returned_rows}

        shap_values = [
            {
                "prediction_id": id_by_customer[s["customer_id"]],
                "base_value": s["base_value"],
                "feature_importance": s["feature_importance"],
                "explanation_text": s["explanation_text"],
            }
            for s in shap_batch
        ]
        shap_stmt = pg_insert(ShapExplanation).values(shap_values)
        shap_stmt = shap_stmt.on_conflict_do_update(
            index_elements=["prediction_id"],
            set_={
                "base_value": shap_stmt.excluded.base_value,
                "feature_importance": shap_stmt.excluded.feature_importance,
                "explanation_text": shap_stmt.excluded.explanation_text,
            },
        )
        db.execute(shap_stmt)

        ret_values = [
            {
                "prediction_id": id_by_customer[p["customer_id"]],
                "retention_status": "pending",
                "monthly_charges": p["monthly_charges"],
                "monthly_revenue_saved": 0,
                "annual_revenue_saved": 0,
            }
            for p in pred_batch
        ]
        ret_stmt = pg_insert(RetentionTracking).values(ret_values)
        ret_stmt = ret_stmt.on_conflict_do_update(
            index_elements=["prediction_id"],
            set_={
                "monthly_charges": ret_stmt.excluded.monthly_charges,
            },
        )
        db.execute(ret_stmt)

    register_generated_report(target_ds_uuid, "All Customer Predictions", "csv", prediction_path, db=db)
    register_generated_report(target_ds_uuid, "SHAP Customer Explanations", "csv", shap_path, db=db)
    register_generated_report(target_ds_uuid, "SHAP Global Importance", "csv", global_shap_path, db=db)

    db.commit()

    high_risk = sum(1 for r in prediction_rows if r["risk_level"] == "high")
    med_risk = sum(1 for r in prediction_rows if r["risk_level"] == "medium")
    low_risk = sum(1 for r in prediction_rows if r["risk_level"] == "low")
    total_rar = round(sum(r["expected_revenue_at_risk"] for r in prediction_rows), 2)

    return {
        "training_run_id": str(run_uuid),
        "dataset_id": str(target_ds_uuid),
        "total_customers": len(prediction_rows),
        "high_risk_count": high_risk,
        "medium_risk_count": med_risk,
        "low_risk_count": low_risk,
        "total_revenue_at_risk": total_rar,
        "global_shap_top_5": global_importance[:5],
        "predictions_csv": prediction_path.relative_to(BASE_DIR).as_posix(),
        "shap_csv": shap_path.relative_to(BASE_DIR).as_posix(),
    }


def explain_model(dataset_id: str, training_run_id: str) -> dict[str, Any]:
    with SessionLocal() as db:
        return run_predictions_and_shap_service(db, dataset_id, training_run_id)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Predict churn for all customers, save SHAP explanations, and seed retention tracking."
    )
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument("--training-run-id", required=True)
    args = parser.parse_args()
    summary = explain_model(args.dataset_id, args.training_run_id)
    print(json.dumps(summary, indent=4))
