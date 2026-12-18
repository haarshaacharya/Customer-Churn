
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from src.database import engine
from typing import Literal

router = APIRouter(prefix="/retention", tags=["Customer Retention"])


class RetentionUpdate(BaseModel):
    retention_status: Literal["pending", "contacted", "retained", "lost"]


@router.get("/{training_run_id}")
def get_retention_records(training_run_id: str):

    with engine.connect() as conn:
        rows = conn.execute(text("""
            SELECT
                mp.id AS prediction_id,
                mp.customer_id,
                mp.risk_level,
                mp.churn_probability,
                rt.retention_status,
                rt.monthly_charges,
                rt.monthly_revenue_saved,
                rt.annual_revenue_saved,
                rt.updated_at
            FROM retention_tracking rt
            JOIN model_predictions mp ON mp.id = rt.prediction_id
            WHERE mp.training_run_id = :training_run_id
            ORDER BY mp.customer_id
        """), {"training_run_id": training_run_id}).mappings().all()

    return {
        "total_customers": len(rows),
        "customers": [dict(row) for row in rows]
    }


@router.patch("/{prediction_id}")
def update_retention_status(
    prediction_id: str,
    update: RetentionUpdate
):

    with engine.begin() as conn:
        result = conn.execute(text("""
            UPDATE retention_tracking
            SET
                retention_status = :status,
                monthly_revenue_saved = CASE
                    WHEN :status = 'retained' THEN monthly_charges
                    ELSE 0
                END,
                annual_revenue_saved = CASE
                    WHEN :status = 'retained' THEN monthly_charges * 12
                    ELSE 0
                END,
                updated_at = CURRENT_TIMESTAMP
            WHERE prediction_id = :prediction_id
            RETURNING prediction_id, retention_status,
                      monthly_charges, monthly_revenue_saved,
                      annual_revenue_saved, updated_at
        """), {
            "status": update.retention_status,
            "prediction_id": prediction_id
        }).mappings().first()

    if not result:
        raise HTTPException(404, "Retention record not found")

    return {
        "message": "Retention status updated successfully",
        "record": dict(result)
    }


@router.get("/revenue/summary/{training_run_id}")
def get_revenue_summary(training_run_id: str):

    with engine.connect() as conn:
        result = conn.execute(text("""
            SELECT
                COUNT(*) AS total_customers,
                COUNT(*) FILTER (
                    WHERE rt.retention_status = 'pending'
                ) AS pending_customers,
                COUNT(*) FILTER (
                    WHERE rt.retention_status = 'contacted'
                ) AS contacted_customers,
                COUNT(*) FILTER (
                    WHERE rt.retention_status = 'retained'
                ) AS retained_customers,
                COUNT(*) FILTER (
                    WHERE rt.retention_status = 'lost'
                ) AS lost_customers,
                COALESCE(SUM(rt.monthly_revenue_saved), 0)
                    AS total_monthly_revenue_saved,
                COALESCE(SUM(rt.annual_revenue_saved), 0)
                    AS total_annual_revenue_saved
            FROM retention_tracking rt
            JOIN model_predictions mp ON mp.id = rt.prediction_id
            WHERE mp.training_run_id = :training_run_id
        """), {
            "training_run_id": training_run_id
        }).mappings().one()

    return dict(result)
