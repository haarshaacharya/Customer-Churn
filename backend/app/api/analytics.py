from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.core.deps import enforce_company_access, get_current_user, parse_uuid
from backend.app.database import get_db
from backend.app.db_models.dataset import Dataset
from backend.app.db_models.model_prediction import ModelPrediction
from backend.app.db_models.model_training_run import ModelTrainingRun
from backend.app.db_models.retention_tracking import RetentionTracking
from backend.app.db_models.user import User
from src.models.evaluate import compute_ai_grade

router = APIRouter(prefix="/analytics", tags=["Dashboard Analytics"])


@router.get("/dashboard")
def get_dashboard_analytics(
    dataset_id: str | None = Query(default=None),
    training_run_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ds_query = db.query(Dataset)
    if current_user.role != "platform_super_admin":
        ds_query = ds_query.filter(Dataset.company_id == current_user.company_id)

    datasets = ds_query.order_by(Dataset.created_at.desc()).all()

    selected_run: ModelTrainingRun | None = None
    selected_dataset: Dataset | None = None

    if training_run_id:
        run_uuid = parse_uuid(training_run_id, "training_run_id")
        selected_run = db.query(ModelTrainingRun).filter(ModelTrainingRun.id == run_uuid).first()
        if not selected_run:
            raise HTTPException(404, "Training run not found")
        selected_dataset = db.query(Dataset).filter(Dataset.id == selected_run.dataset_id).first()
        if not selected_dataset:
            raise HTTPException(404, "Dataset not found")
        enforce_company_access(current_user, selected_dataset.company_id)
    elif dataset_id:
        ds_uuid = parse_uuid(dataset_id, "dataset_id")
        selected_dataset = db.query(Dataset).filter(Dataset.id == ds_uuid).first()
        if not selected_dataset:
            raise HTTPException(404, "Dataset not found")
        enforce_company_access(current_user, selected_dataset.company_id)
        selected_run = (
            db.query(ModelTrainingRun)
            .filter(
                ModelTrainingRun.dataset_id == selected_dataset.id,
                ModelTrainingRun.training_status == "completed",
            )
            .order_by(ModelTrainingRun.started_at.desc())
            .first()
        )
    else:
        # Pick latest completed training run across company datasets
        run_query = (
            db.query(ModelTrainingRun, Dataset)
            .join(Dataset, Dataset.id == ModelTrainingRun.dataset_id)
            .filter(ModelTrainingRun.training_status == "completed")
        )
        if current_user.role != "platform_super_admin":
            run_query = run_query.filter(Dataset.company_id == current_user.company_id)
        pair = run_query.order_by(ModelTrainingRun.started_at.desc()).first()
        if pair:
            selected_run, selected_dataset = pair
        elif datasets:
            selected_dataset = datasets[0]

    total_customers = 0
    total_predicted_churners = 0
    high_risk_customers = 0
    medium_risk_customers = 0
    low_risk_customers = 0
    revenue_at_risk = 0.0
    revenue_saved = 0.0
    annual_revenue_saved = 0.0
    retention_counts = {"pending": 0, "contacted": 0, "saved": 0, "churned": 0}
    model_performance: dict[str, Any] | None = None

    if selected_run:
        preds = (
            db.query(ModelPrediction, RetentionTracking)
            .outerjoin(RetentionTracking, RetentionTracking.prediction_id == ModelPrediction.id)
            .filter(ModelPrediction.training_run_id == selected_run.id)
            .all()
        )
        total_customers = len(preds)
        for mp, rt in preds:
            if mp.predicted_churn:
                total_predicted_churners += 1
            if mp.risk_level == "high":
                high_risk_customers += 1
            elif mp.risk_level == "medium":
                medium_risk_customers += 1
            else:
                low_risk_customers += 1

            expl = mp.prediction_explanation or {}
            mc = float(rt.monthly_charges) if rt else float(expl.get("monthly_charges", 0.0) or 0.0)
            rar = float(expl.get("expected_revenue_at_risk", round(mc * float(mp.churn_probability), 2)))
            revenue_at_risk += rar

            if rt:
                revenue_saved += float(rt.monthly_revenue_saved)
                annual_revenue_saved += float(rt.annual_revenue_saved)
                if rt.retention_status == "pending":
                    retention_counts["pending"] += 1
                elif rt.retention_status == "contacted":
                    retention_counts["contacted"] += 1
                elif rt.retention_status == "retained":
                    retention_counts["saved"] += 1
                elif rt.retention_status == "lost":
                    retention_counts["churned"] += 1

        grade, summary = compute_ai_grade(selected_run.f1_score, selected_run.roc_auc)
        model_performance = {
            "training_run_id": str(selected_run.id),
            "model_name": selected_run.model_name,
            "grade": grade,
            "summary": summary,
            "accuracy": selected_run.accuracy,
            "precision_score": selected_run.precision_score,
            "recall_score": selected_run.recall_score,
            "f1_score": selected_run.f1_score,
            "roc_auc": selected_run.roc_auc,
        }

    overall_churn_rate = round((total_predicted_churners / total_customers) * 100, 2) if total_customers > 0 else 0.0

    # Recent activity from actual DB datasets & training runs
    recent_activity: list[dict[str, Any]] = []
    for ds in datasets[:5]:
        recent_activity.append({
            "type": "dataset_upload",
            "title": f"Dataset '{ds.name}' ({ds.status})",
            "timestamp": ds.created_at.isoformat() if ds.created_at else None,
            "entity_id": str(ds.id),
        })

    recent_runs_q = db.query(ModelTrainingRun, Dataset).join(Dataset, Dataset.id == ModelTrainingRun.dataset_id)
    if current_user.role != "platform_super_admin":
        recent_runs_q = recent_runs_q.filter(Dataset.company_id == current_user.company_id)
    for run_item, ds_item in recent_runs_q.order_by(ModelTrainingRun.started_at.desc()).limit(5).all():
        recent_activity.append({
            "type": "training_run",
            "title": f"{run_item.model_name} on '{ds_item.name}' ({run_item.training_status})",
            "timestamp": run_item.started_at.isoformat() if run_item.started_at else None,
            "entity_id": str(run_item.id),
        })

    recent_activity.sort(key=lambda x: x["timestamp"] or "", reverse=True)

    return {
        "total_datasets": len(datasets),
        "active_dataset_id": str(selected_dataset.id) if selected_dataset else None,
        "active_dataset_name": selected_dataset.name if selected_dataset else None,
        "active_training_run_id": str(selected_run.id) if selected_run else None,
        "total_customers": total_customers,
        "total_predicted_churners": total_predicted_churners,
        "high_risk_customers": high_risk_customers,
        "medium_risk_customers": medium_risk_customers,
        "low_risk_customers": low_risk_customers,
        "overall_churn_rate": overall_churn_rate,
        "revenue_at_risk": round(revenue_at_risk, 2),
        "revenue_saved": round(revenue_saved, 2),
        "annual_revenue_saved": round(annual_revenue_saved, 2),
        "model_performance": model_performance,
        "risk_distribution": [
            {"name": "High Risk", "value": high_risk_customers},
            {"name": "Medium Risk", "value": medium_risk_customers},
            {"name": "Low Risk", "value": low_risk_customers},
        ],
        "retention_breakdown": retention_counts,
        "recent_activity": recent_activity[:8],
    }
