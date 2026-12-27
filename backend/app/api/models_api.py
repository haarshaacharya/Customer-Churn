from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.core.deps import enforce_company_access, get_current_user, parse_uuid, require_roles
from backend.app.core.logging_config import logger
from backend.app.database import SessionLocal, get_db
from backend.app.db_models.dataset import Dataset
from backend.app.db_models.model_evaluation import ModelEvaluation
from backend.app.db_models.model_prediction import ModelPrediction
from backend.app.db_models.model_training_run import ModelTrainingRun
from backend.app.db_models.retention_tracking import RetentionTracking
from backend.app.db_models.shap_explanation import ShapExplanation
from backend.app.db_models.user import User
from src.models.evaluate import build_ai_report_card, evaluate_models_service
from src.models.playbooks import generate_customer_playbooks
from src.models.predict_all import run_predictions_and_shap_service
from src.models.train import train_models_service
from src.models.whatif import run_whatif_simulation

models_router = APIRouter(prefix="/models", tags=["Machine Learning"])
predictions_router = APIRouter(prefix="/predictions", tags=["Predictions & What-If"])
explainability_router = APIRouter(prefix="/explainability", tags=["Explainability (SHAP)"])


class TrainRequest(BaseModel):
    id_column: str | None = None
    target_column: str | None = None
    revenue_column: str | None = None
    run_predictions: bool = True
    async_mode: bool = False


class PredictRequest(BaseModel):
    scoring_dataset_id: uuid.UUID | None = None


class WhatIfRequest(BaseModel):
    prediction_id: uuid.UUID | None = None
    customer_features: dict[str, Any] | None = None
    interventions: dict[str, Any] = Field(default_factory=dict)


def _get_authorized_run(db: Session, training_run_id: str | uuid.UUID, current_user: User) -> tuple[ModelTrainingRun, Dataset]:
    run_uuid = parse_uuid(training_run_id, "training_run_id")
    run = db.query(ModelTrainingRun).filter(ModelTrainingRun.id == run_uuid).first()
    if not run:
        raise HTTPException(404, "Training run not found")
    ds = db.query(Dataset).filter(Dataset.id == run.dataset_id).first()
    if not ds:
        raise HTTPException(404, "Parent dataset not found")
    enforce_company_access(current_user, ds.company_id)
    return run, ds


def _execute_training_job_bg(
    dataset_id: uuid.UUID,
    training_run_id: uuid.UUID,
    user_id: uuid.UUID,
    id_column: str | None,
    target_column: str | None,
    revenue_column: str | None,
    run_predictions: bool,
) -> None:
    db = SessionLocal()
    try:
        train_models_service(
            db,
            dataset_id,
            user_id=user_id,
            training_run_id=training_run_id,
            id_column=id_column,
            target_column=target_column,
            revenue_column=revenue_column,
        )
        if run_predictions:
            run_predictions_and_shap_service(db, dataset_id, training_run_id)
    except Exception:
        logger.exception("Background ML training job failed", extra={"training_run_id": str(training_run_id)})
    finally:
        db.close()


@models_router.post("/train/{dataset_id}")
def start_model_training(
    dataset_id: str,
    background_tasks: BackgroundTasks,
    payload: TrainRequest | None = None,
    current_user: User = Depends(require_roles("platform_super_admin", "company_admin", "data_analyst")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    req = payload or TrainRequest()
    ds_uuid = parse_uuid(dataset_id, "dataset_id")
    ds = db.query(Dataset).filter(Dataset.id == ds_uuid).first()
    if not ds:
        raise HTTPException(404, "Dataset not found")
    enforce_company_access(current_user, ds.company_id)

    if ds.status != "ready":
        raise HTTPException(400, "Dataset must be validated and cleaned before training")

    if req.async_mode:
        run = ModelTrainingRun(
            id=uuid.uuid4(),
            dataset_id=ds.id,
            created_by=current_user.id,
            model_name="Model Comparison",
            algorithm="Logistic Regression, Random Forest, XGBoost",
            training_status="pending",
            training_parameters={},
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        background_tasks.add_task(
            _execute_training_job_bg,
            ds.id,
            run.id,
            current_user.id,
            req.id_column,
            req.target_column,
            req.revenue_column,
            req.run_predictions,
        )
        return {
            "message": "Model training started in background",
            "training_run_id": str(run.id),
            "dataset_id": str(ds.id),
            "training_status": run.training_status,
        }

    try:
        info = train_models_service(
            db,
            ds.id,
            user_id=current_user.id,
            id_column=req.id_column,
            target_column=req.target_column,
            revenue_column=req.revenue_column,
        )
        prediction_summary = None
        if req.run_predictions:
            prediction_summary = run_predictions_and_shap_service(
                db,
                ds.id,
                info["training_run_id"],
            )
        return {
            "message": "Model training and evaluation completed",
            "training_run_id": info["training_run_id"],
            "dataset_id": str(ds.id),
            "training_status": "completed",
            "model_info": info,
            "prediction_summary": prediction_summary,
        }
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except Exception:
        logger.exception("Synchronous ML training failed", extra={"dataset_id": str(ds.id)})
        raise HTTPException(500, "Model training failed due to an internal error.")


@models_router.get("/runs")
def list_training_runs(
    dataset_id: uuid.UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    query = db.query(ModelTrainingRun, Dataset.name).join(Dataset, Dataset.id == ModelTrainingRun.dataset_id)
    if current_user.role != "platform_super_admin":
        query = query.filter(Dataset.company_id == current_user.company_id)
    if dataset_id is not None:
        query = query.filter(ModelTrainingRun.dataset_id == dataset_id)

    total = query.count()
    rows = (
        query.order_by(ModelTrainingRun.started_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    items = [
        {
            "id": str(run.id),
            "dataset_id": str(run.dataset_id),
            "dataset_name": ds_name,
            "model_name": run.model_name,
            "algorithm": run.algorithm,
            "training_status": run.training_status,
            "training_rows": run.training_rows,
            "validation_rows": run.validation_rows,
            "test_rows": run.test_rows,
            "accuracy": run.accuracy,
            "precision_score": run.precision_score,
            "recall_score": run.recall_score,
            "f1_score": run.f1_score,
            "roc_auc": run.roc_auc,
            "confusion_matrix": run.confusion_matrix,
            "error_message": run.error_message,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        }
        for run, ds_name in rows
    ]
    return {"total": total, "page": page, "page_size": page_size, "items": items}


@models_router.get("/runs/{training_run_id}")
def get_training_run_detail(
    training_run_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    run, ds = _get_authorized_run(db, training_run_id, current_user)
    evals = (
        db.query(ModelEvaluation)
        .filter(ModelEvaluation.training_run_id == run.id)
        .order_by(ModelEvaluation.evaluation_type, ModelEvaluation.f1_score.desc())
        .all()
    )
    params = run.training_parameters or {}
    return {
        "id": str(run.id),
        "dataset_id": str(run.dataset_id),
        "dataset_name": ds.name,
        "model_name": run.model_name,
        "algorithm": run.algorithm,
        "training_status": run.training_status,
        "training_rows": run.training_rows,
        "validation_rows": run.validation_rows,
        "test_rows": run.test_rows,
        "accuracy": run.accuracy,
        "precision_score": run.precision_score,
        "recall_score": run.recall_score,
        "f1_score": run.f1_score,
        "roc_auc": run.roc_auc,
        "confusion_matrix": run.confusion_matrix,
        "feature_schema": params.get("feature_schema", []),
        "revenue_column": params.get("revenue_column"),
        "global_shap": params.get("global_shap", []),
        "error_message": run.error_message,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "evaluations": [
            {
                "id": str(e.id),
                "model_name": e.model_name,
                "evaluation_type": e.evaluation_type,
                "accuracy": e.accuracy,
                "precision_score": e.precision_score,
                "recall_score": e.recall_score,
                "f1_score": e.f1_score,
                "roc_auc": e.roc_auc,
                "confusion_matrix": e.confusion_matrix,
                "classification_report": e.classification_report,
                "sample_count": e.sample_count,
            }
            for e in evals
        ],
    }


@models_router.post("/runs/{training_run_id}/evaluate")
def trigger_evaluation(
    training_run_id: str,
    current_user: User = Depends(require_roles("platform_super_admin", "company_admin", "data_analyst")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    run, _ = _get_authorized_run(db, training_run_id, current_user)
    if run.training_status != "completed":
        raise HTTPException(400, "Model training must be completed before evaluation")
    return evaluate_models_service(db, run.dataset_id, run.id)


@models_router.get("/runs/{training_run_id}/comparison")
def get_model_comparison(
    training_run_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    run, _ = _get_authorized_run(db, training_run_id, current_user)
    evals = (
        db.query(ModelEvaluation)
        .filter(ModelEvaluation.training_run_id == run.id)
        .order_by(ModelEvaluation.evaluation_type, ModelEvaluation.f1_score.desc())
        .all()
    )
    return {
        "training_run_id": str(run.id),
        "selected_model": run.model_name,
        "comparisons": [
            {
                "model_name": e.model_name,
                "evaluation_type": e.evaluation_type,
                "accuracy": e.accuracy,
                "precision_score": e.precision_score,
                "recall_score": e.recall_score,
                "f1_score": e.f1_score,
                "roc_auc": e.roc_auc,
                "confusion_matrix": e.confusion_matrix,
                "sample_count": e.sample_count,
            }
            for e in evals
        ],
    }


@models_router.get("/runs/{training_run_id}/report-card")
def get_ai_report_card(
    training_run_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    run, _ = _get_authorized_run(db, training_run_id, current_user)
    return build_ai_report_card(db, run.id)


@models_router.post("/runs/{training_run_id}/predict")
def generate_predictions(
    training_run_id: str,
    payload: PredictRequest | None = None,
    current_user: User = Depends(require_roles("platform_super_admin", "company_admin", "data_analyst")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    run, _ = _get_authorized_run(db, training_run_id, current_user)
    scoring_id = payload.scoring_dataset_id if payload else None
    if scoring_id is not None:
        scoring_ds = db.query(Dataset).filter(Dataset.id == scoring_id).first()
        if not scoring_ds:
            raise HTTPException(404, "Scoring dataset not found")
        enforce_company_access(current_user, scoring_ds.company_id)

    try:
        return run_predictions_and_shap_service(
            db,
            run.dataset_id,
            run.id,
            scoring_dataset_id=scoring_id,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc))


# --------------------------------------------------
# PREDICTIONS LISTING, DETAILS & WHAT-IF
# --------------------------------------------------
@predictions_router.get("/{training_run_id}")
def list_predictions(
    training_run_id: str,
    risk_level: str | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_by: str = Query(default="revenue_at_risk"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    run, _ = _get_authorized_run(db, training_run_id, current_user)
    query = (
        db.query(ModelPrediction, RetentionTracking, ShapExplanation)
        .outerjoin(RetentionTracking, RetentionTracking.prediction_id == ModelPrediction.id)
        .outerjoin(ShapExplanation, ShapExplanation.prediction_id == ModelPrediction.id)
        .filter(ModelPrediction.training_run_id == run.id)
    )
    if risk_level:
        query = query.filter(ModelPrediction.risk_level == risk_level.strip().lower())
    if search:
        query = query.filter(ModelPrediction.customer_id.ilike(f"%{search.strip()}%"))

    total = query.count()

    rar_expr = func.coalesce(RetentionTracking.monthly_charges, 0) * ModelPrediction.churn_probability
    mc_expr = func.coalesce(RetentionTracking.monthly_charges, 0)
    sort_col_map = {
        "revenue_at_risk": rar_expr,
        "churn_probability": ModelPrediction.churn_probability,
        "monthly_charges": mc_expr,
        "customer_id": ModelPrediction.customer_id,
    }
    order_col = sort_col_map.get(sort_by, rar_expr)
    order_expr = order_col.asc() if sort_dir.lower() == "asc" else order_col.desc()

    rows = (
        query.order_by(order_expr, ModelPrediction.customer_id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    records: list[dict[str, Any]] = []
    for pred, ret, shap_row in rows:
        expl = pred.prediction_explanation or {}
        monthly_charges = float(ret.monthly_charges) if ret else float(expl.get("monthly_charges", 0.0) or 0.0)
        rar = float(expl.get("expected_revenue_at_risk", round(monthly_charges * pred.churn_probability, 2)))
        records.append({
            "prediction_id": str(pred.id),
            "training_run_id": str(pred.training_run_id),
            "customer_id": pred.customer_id,
            "churn_probability": round(float(pred.churn_probability), 4),
            "risk_level": pred.risk_level,
            "predicted_churn": bool(pred.predicted_churn),
            "monthly_charges": round(monthly_charges, 2),
            "expected_revenue_at_risk": round(rar, 2),
            "retention_status": ret.retention_status if ret else "pending",
            "top_reasons": expl.get("top_reasons", []),
            "explanation_text": shap_row.explanation_text if shap_row else None,
        })

    return {
        "training_run_id": str(run.id),
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": records,
    }


@predictions_router.get("/detail/{prediction_id}")
def get_prediction_detail(
    prediction_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    pred_uuid = parse_uuid(prediction_id, "prediction_id")
    pred = db.query(ModelPrediction).filter(ModelPrediction.id == pred_uuid).first()
    if not pred:
        raise HTTPException(404, "Prediction not found")

    run, _ = _get_authorized_run(db, pred.training_run_id, current_user)
    shap_row = db.query(ShapExplanation).filter(ShapExplanation.prediction_id == pred.id).first()
    ret = db.query(RetentionTracking).filter(RetentionTracking.prediction_id == pred.id).first()

    expl = pred.prediction_explanation or {}
    monthly_charges = float(ret.monthly_charges) if ret else float(expl.get("monthly_charges", 0.0) or 0.0)
    rar = float(expl.get("expected_revenue_at_risk", round(monthly_charges * pred.churn_probability, 2)))
    features = expl.get("customer_features") or {}
    drivers = shap_row.feature_importance if shap_row else expl.get("top_reasons", [])
    playbooks = expl.get("playbooks") or generate_customer_playbooks(
        customer_features=features,
        shap_drivers=drivers,
        risk_level=pred.risk_level,
        monthly_charges=monthly_charges,
    )

    return {
        "prediction_id": str(pred.id),
        "training_run_id": str(run.id),
        "customer_id": pred.customer_id,
        "churn_probability": round(float(pred.churn_probability), 4),
        "risk_level": pred.risk_level,
        "predicted_churn": bool(pred.predicted_churn),
        "monthly_charges": round(monthly_charges, 2),
        "expected_revenue_at_risk": round(rar, 2),
        "retention_status": ret.retention_status if ret else "pending",
        "monthly_revenue_saved": float(ret.monthly_revenue_saved) if ret else 0.0,
        "annual_revenue_saved": float(ret.annual_revenue_saved) if ret else 0.0,
        "customer_features": features,
        "feature_schema": (run.training_parameters or {}).get("feature_schema", []),
        "shap": {
            "base_value": shap_row.base_value if shap_row else None,
            "explanation_text": shap_row.explanation_text if shap_row else None,
            "drivers": drivers,
            "positive_drivers": [d for d in drivers if float(d.get("shap_value", 0)) > 0],
            "negative_drivers": [d for d in drivers if float(d.get("shap_value", 0)) < 0],
        },
        "playbooks": playbooks,
    }


@predictions_router.post("/whatif/{training_run_id}")
def simulate_what_if(
    training_run_id: str,
    payload: WhatIfRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    run, _ = _get_authorized_run(db, training_run_id, current_user)
    if not run.model_file_path:
        raise HTTPException(400, "Model artifact path missing for this training run")

    base_features = payload.customer_features
    if payload.prediction_id is not None:
        pred = (
            db.query(ModelPrediction)
            .filter(ModelPrediction.id == payload.prediction_id, ModelPrediction.training_run_id == run.id)
            .first()
        )
        if not pred:
            raise HTTPException(404, "Prediction record not found for this training run")
        base_features = (pred.prediction_explanation or {}).get("customer_features")

    if not base_features:
        raise HTTPException(400, "Customer feature profile unavailable; re-run predictions or supply customer_features")

    try:
        return run_whatif_simulation(
            model_file_path=run.model_file_path,
            base_features=base_features,
            interventions=payload.interventions,
            revenue_column=(run.training_parameters or {}).get("revenue_column"),
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))


# --------------------------------------------------
# EXPLAINABILITY ROUTES
# --------------------------------------------------
@explainability_router.get("/{training_run_id}/global")
def get_global_shap(
    training_run_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    run, _ = _get_authorized_run(db, training_run_id, current_user)
    params = run.training_parameters or {}
    return {
        "training_run_id": str(run.id),
        "model_name": run.model_name,
        "global_feature_importance": params.get("global_shap", []),
    }


@explainability_router.get("/customer/{prediction_id}")
def get_customer_shap(
    prediction_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    detail = get_prediction_detail(prediction_id, current_user=current_user, db=db)
    return {
        "prediction_id": detail["prediction_id"],
        "customer_id": detail["customer_id"],
        "churn_probability": detail["churn_probability"],
        "risk_level": detail["risk_level"],
        "shap": detail["shap"],
        "playbooks": detail["playbooks"],
    }
