from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.app.core.deps import enforce_company_access, get_current_user, parse_uuid, require_roles
from backend.app.database import get_db
from backend.app.db_models.dataset import Dataset
from backend.app.db_models.model_prediction import ModelPrediction
from backend.app.db_models.model_training_run import ModelTrainingRun
from backend.app.db_models.retention_tracking import RetentionTracking
from backend.app.db_models.user import User

router = APIRouter(prefix="/retention", tags=["Customer Retention"])

CANONICAL_TO_DISPLAY = {
    "pending": "Pending",
    "contacted": "Contacted",
    "retained": "Saved",
    "lost": "Churned",
}

INPUT_TO_CANONICAL = {
    "pending": "pending",
    "contacted": "contacted",
    "retained": "retained",
    "saved": "retained",
    "lost": "lost",
    "churned": "lost",
}


def normalize_retention_status(status_value: str) -> str:
    key = status_value.strip().lower()
    if key not in INPUT_TO_CANONICAL:
        raise HTTPException(
            422,
            f"Unsupported retention_status '{status_value}'. Use Pending/Contacted/Saved/Churned or pending/contacted/retained/lost.",
        )
    return INPUT_TO_CANONICAL[key]


class RetentionUpdate(BaseModel):
    retention_status: Literal[
        "pending", "contacted", "retained", "lost",
        "Pending", "Contacted", "Saved", "Churned",
        "saved", "churned",
    ]


def _authorize_run(db: Session, training_run_id: str, current_user: User) -> ModelTrainingRun:
    run_uuid = parse_uuid(training_run_id, "training_run_id")
    run = db.query(ModelTrainingRun).filter(ModelTrainingRun.id == run_uuid).first()
    if not run:
        raise HTTPException(404, "Training run not found")
    ds = db.query(Dataset).filter(Dataset.id == run.dataset_id).first()
    if not ds:
        raise HTTPException(404, "Dataset not found")
    enforce_company_access(current_user, ds.company_id)
    return run


@router.get("/{training_run_id}")
def get_retention_records(
    training_run_id: str,
    risk_level: str | None = Query(default=None),
    retention_status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    run = _authorize_run(db, training_run_id, current_user)

    query = (
        db.query(RetentionTracking, ModelPrediction)
        .join(ModelPrediction, ModelPrediction.id == RetentionTracking.prediction_id)
        .filter(ModelPrediction.training_run_id == run.id)
    )

    if risk_level:
        query = query.filter(ModelPrediction.risk_level == risk_level.strip().lower())
    if retention_status:
        canonical = normalize_retention_status(retention_status)
        query = query.filter(RetentionTracking.retention_status == canonical)
    if search:
        query = query.filter(ModelPrediction.customer_id.ilike(f"%{search.strip()}%"))

    total = query.count()
    rows = (
        query.order_by(ModelPrediction.churn_probability.desc(), ModelPrediction.customer_id)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    customers = []
    for rt, mp in rows:
        expl = mp.prediction_explanation or {}
        mc = float(rt.monthly_charges)
        rar = float(expl.get("expected_revenue_at_risk", round(mc * float(mp.churn_probability), 2)))
        customers.append({
            "prediction_id": str(mp.id),
            "customer_id": mp.customer_id,
            "risk_level": mp.risk_level,
            "churn_probability": round(float(mp.churn_probability), 4),
            "retention_status": rt.retention_status,
            "display_status": CANONICAL_TO_DISPLAY.get(rt.retention_status, rt.retention_status),
            "monthly_charges": round(mc, 2),
            "expected_revenue_at_risk": round(rar, 2),
            "monthly_revenue_saved": float(rt.monthly_revenue_saved),
            "annual_revenue_saved": float(rt.annual_revenue_saved),
            "updated_at": rt.updated_at.isoformat() if rt.updated_at else None,
        })

    return {
        "total_customers": total,
        "page": page,
        "page_size": page_size,
        "customers": customers,
    }


@router.patch("/{prediction_id}")
def update_retention_status(
    prediction_id: str,
    update: RetentionUpdate,
    current_user: User = Depends(require_roles("platform_super_admin", "company_admin", "data_analyst", "retention_manager")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    pred_uuid = parse_uuid(prediction_id, "prediction_id")
    pred = db.query(ModelPrediction).filter(ModelPrediction.id == pred_uuid).first()
    if not pred:
        raise HTTPException(404, "Prediction record not found")

    _authorize_run(db, str(pred.training_run_id), current_user)

    rt = db.query(RetentionTracking).filter(RetentionTracking.prediction_id == pred.id).first()
    if not rt:
        raise HTTPException(404, "Retention record not found")

    canonical_status = normalize_retention_status(update.retention_status)
    rt.retention_status = canonical_status
    if canonical_status == "retained":
        rt.monthly_revenue_saved = rt.monthly_charges
        rt.annual_revenue_saved = rt.monthly_charges * 12
    else:
        rt.monthly_revenue_saved = 0
        rt.annual_revenue_saved = 0

    db.commit()
    db.refresh(rt)

    return {
        "message": "Retention status updated successfully",
        "record": {
            "prediction_id": str(rt.prediction_id),
            "retention_status": rt.retention_status,
            "display_status": CANONICAL_TO_DISPLAY.get(rt.retention_status, rt.retention_status),
            "monthly_charges": float(rt.monthly_charges),
            "monthly_revenue_saved": float(rt.monthly_revenue_saved),
            "annual_revenue_saved": float(rt.annual_revenue_saved),
            "updated_at": rt.updated_at.isoformat() if rt.updated_at else None,
        },
    }


@router.get("/revenue/summary/{training_run_id}")
def get_revenue_summary(
    training_run_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    run = _authorize_run(db, training_run_id, current_user)

    rows = (
        db.query(RetentionTracking, ModelPrediction)
        .join(ModelPrediction, ModelPrediction.id == RetentionTracking.prediction_id)
        .filter(ModelPrediction.training_run_id == run.id)
        .all()
    )

    total = len(rows)
    pending = sum(1 for rt, _ in rows if rt.retention_status == "pending")
    contacted = sum(1 for rt, _ in rows if rt.retention_status == "contacted")
    retained = sum(1 for rt, _ in rows if rt.retention_status == "retained")
    lost = sum(1 for rt, _ in rows if rt.retention_status == "lost")

    monthly_saved = round(sum(float(rt.monthly_revenue_saved) for rt, _ in rows), 2)
    annual_saved = round(sum(float(rt.annual_revenue_saved) for rt, _ in rows), 2)
    total_rar = round(
        sum(
            float((mp.prediction_explanation or {}).get("expected_revenue_at_risk", float(rt.monthly_charges) * float(mp.churn_probability)))
            for rt, mp in rows
        ),
        2,
    )
    resolved_count = retained + lost
    save_rate_pct = round((retained / resolved_count) * 100, 2) if resolved_count > 0 else 0.0

    return {
        "training_run_id": str(run.id),
        "total_customers": total,
        "pending_customers": pending,
        "contacted_customers": contacted,
        "retained_customers": retained,
        "saved_customers": retained,
        "lost_customers": lost,
        "churned_customers": lost,
        "total_monthly_revenue_at_risk": total_rar,
        "total_monthly_revenue_saved": monthly_saved,
        "total_annual_revenue_saved": annual_saved,
        "save_rate_pct": save_rate_pct,
    }


@router.get("/analytics/{training_run_id}")
def get_retention_analytics(
    training_run_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    run = _authorize_run(db, training_run_id, current_user)
    rows = (
        db.query(RetentionTracking, ModelPrediction)
        .join(ModelPrediction, ModelPrediction.id == RetentionTracking.prediction_id)
        .filter(ModelPrediction.training_run_id == run.id)
        .all()
    )

    by_risk: dict[str, dict[str, Any]] = {}
    for tier in ("high", "medium", "low"):
        by_risk[tier] = {
            "risk_level": tier,
            "total": 0,
            "pending": 0,
            "contacted": 0,
            "saved": 0,
            "churned": 0,
            "revenue_at_risk": 0.0,
            "monthly_revenue_saved": 0.0,
        }

    for rt, mp in rows:
        tier = mp.risk_level if mp.risk_level in by_risk else "low"
        bucket = by_risk[tier]
        bucket["total"] += 1
        if rt.retention_status == "pending":
            bucket["pending"] += 1
        elif rt.retention_status == "contacted":
            bucket["contacted"] += 1
        elif rt.retention_status == "retained":
            bucket["saved"] += 1
        elif rt.retention_status == "lost":
            bucket["churned"] += 1

        expl = mp.prediction_explanation or {}
        rar = float(expl.get("expected_revenue_at_risk", float(rt.monthly_charges) * float(mp.churn_probability)))
        bucket["revenue_at_risk"] = round(bucket["revenue_at_risk"] + rar, 2)
        bucket["monthly_revenue_saved"] = round(bucket["monthly_revenue_saved"] + float(rt.monthly_revenue_saved), 2)

    return {
        "training_run_id": str(run.id),
        "by_risk_level": list(by_risk.values()),
    }
