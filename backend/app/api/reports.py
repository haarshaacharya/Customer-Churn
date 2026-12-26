from __future__ import annotations

import csv
import json
import uuid
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.app.api.retention import CANONICAL_TO_DISPLAY
from backend.app.core.deps import enforce_company_access, get_current_user, parse_uuid, require_roles
from backend.app.database import get_db
from backend.app.db_models.company import Company
from backend.app.db_models.dataset import Dataset
from backend.app.db_models.generated_report import GeneratedReport
from backend.app.db_models.model_prediction import ModelPrediction
from backend.app.db_models.model_training_run import ModelTrainingRun
from backend.app.db_models.retention_tracking import RetentionTracking
from backend.app.db_models.user import User
from src.models.evaluate import compute_ai_grade
from backend.app.reports.report_registry import register_generated_report
from backend.app.reports.pdf_generator import generate_executive_brief_pdf

router = APIRouter(prefix="/reports", tags=["Reports & Executive Brief"])

BASE_DIR = Path(__file__).resolve().parents[3]
REPORTS_OUTPUT_DIR = BASE_DIR / "data" / "reports"
REPORTS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


class GenerateReportRequest(BaseModel):
    report_format: Literal["csv", "pdf", "json"] = "pdf"


def _build_executive_brief_payload(db: Session, run: ModelTrainingRun, ds: Dataset) -> dict[str, Any]:
    company = db.query(Company).filter(Company.id == ds.company_id).first() if ds.company_id else None
    rows = (
        db.query(ModelPrediction, RetentionTracking)
        .outerjoin(RetentionTracking, RetentionTracking.prediction_id == ModelPrediction.id)
        .filter(ModelPrediction.training_run_id == run.id)
        .all()
    )

    accounts: list[dict[str, Any]] = []
    pending = contacted = saved = churned = 0
    total_rar = 0.0
    total_monthly_saved = 0.0
    total_annual_saved = 0.0
    high_risk = 0

    for mp, rt in rows:
        expl = mp.prediction_explanation or {}
        mc = float(rt.monthly_charges) if rt else float(expl.get("monthly_charges", 0.0) or 0.0)
        rar = float(expl.get("expected_revenue_at_risk", round(mc * float(mp.churn_probability), 2)))
        total_rar += rar
        if mp.risk_level == "high":
            high_risk += 1

        status_val = rt.retention_status if rt else "pending"
        if status_val == "pending":
            pending += 1
        elif status_val == "contacted":
            contacted += 1
        elif status_val == "retained":
            saved += 1
        elif status_val == "lost":
            churned += 1

        if rt:
            total_monthly_saved += float(rt.monthly_revenue_saved)
            total_annual_saved += float(rt.annual_revenue_saved)

        accounts.append({
            "prediction_id": str(mp.id),
            "customer_id": mp.customer_id,
            "risk_level": mp.risk_level,
            "churn_probability": round(float(mp.churn_probability), 4),
            "monthly_charges": round(mc, 2),
            "expected_revenue_at_risk": round(rar, 2),
            "retention_status": status_val,
            "display_status": CANONICAL_TO_DISPLAY.get(status_val, status_val),
        })

    accounts.sort(key=lambda a: a["expected_revenue_at_risk"], reverse=True)
    grade, reliability_summary = compute_ai_grade(run.f1_score, run.roc_auc)
    global_shap = (run.training_parameters or {}).get("global_shap", [])

    return {
        "training_run_id": str(run.id),
        "dataset_id": str(ds.id),
        "company_name": company.name if company else "SmartChurn Workspace",
        "dataset_name": ds.name,
        "model_name": run.model_name,
        "model_grade": grade,
        "reliability_summary": reliability_summary,
        "roc_auc": run.roc_auc,
        "f1_score": run.f1_score,
        "total_customers": len(rows),
        "high_risk_customers": high_risk,
        "total_revenue_at_risk": round(total_rar, 2),
        "total_monthly_revenue_saved": round(total_monthly_saved, 2),
        "total_annual_revenue_saved": round(total_annual_saved, 2),
        "top_accounts": accounts[:5],
        "top_churn_reasons": global_shap[:3],
        "retention_summary": {
            "pending_customers": pending,
            "contacted_customers": contacted,
            "saved_customers": saved,
            "churned_customers": churned,
        },
    }


@router.get("")
def list_reports(
    dataset_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    query = db.query(GeneratedReport, Dataset).join(Dataset, Dataset.id == GeneratedReport.dataset_id)
    if current_user.role != "platform_super_admin":
        query = query.filter(Dataset.company_id == current_user.company_id)
    if dataset_id is not None:
        query = query.filter(GeneratedReport.dataset_id == dataset_id)

    rows = query.order_by(GeneratedReport.created_at.desc()).all()
    return [
        {
            "id": str(rep.id),
            "dataset_id": str(rep.dataset_id),
            "dataset_name": ds.name,
            "report_name": rep.report_name,
            "report_type": rep.report_type,
            "file_size_bytes": rep.file_size_bytes,
            "download_url": f"/reports/download/{rep.id}",
            "created_at": rep.created_at.isoformat() if rep.created_at else None,
        }
        for rep, ds in rows
    ]


@router.get("/executive-brief/{training_run_id}")
def get_executive_brief(
    training_run_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    run_uuid = parse_uuid(training_run_id, "training_run_id")
    run = db.query(ModelTrainingRun).filter(ModelTrainingRun.id == run_uuid).first()
    if not run:
        raise HTTPException(404, "Training run not found")
    ds = db.query(Dataset).filter(Dataset.id == run.dataset_id).first()
    if not ds:
        raise HTTPException(404, "Dataset not found")
    enforce_company_access(current_user, ds.company_id)
    return _build_executive_brief_payload(db, run, ds)


@router.post("/generate/{training_run_id}")
def generate_report(
    training_run_id: str,
    payload: GenerateReportRequest | None = None,
    current_user: User = Depends(require_roles("platform_super_admin", "company_admin", "data_analyst", "retention_manager", "executive")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    req = payload or GenerateReportRequest()
    run_uuid = parse_uuid(training_run_id, "training_run_id")
    run = db.query(ModelTrainingRun).filter(ModelTrainingRun.id == run_uuid).first()
    if not run:
        raise HTTPException(404, "Training run not found")
    ds = db.query(Dataset).filter(Dataset.id == run.dataset_id).first()
    if not ds:
        raise HTTPException(404, "Dataset not found")
    enforce_company_access(current_user, ds.company_id)

    brief = _build_executive_brief_payload(db, run, ds)
    out_dir = REPORTS_OUTPUT_DIR / str(ds.id)
    out_dir.mkdir(parents=True, exist_ok=True)
    suffix = uuid.uuid4().hex[:8]

    if req.report_format == "pdf":
        file_path = out_dir / f"executive_brief_{run.id}_{suffix}.pdf"
        generate_executive_brief_pdf(brief, file_path)
        report_name = f"Executive Churn Brief ({ds.name})"
    elif req.report_format == "json":
        file_path = out_dir / f"executive_brief_{run.id}_{suffix}.json"
        file_path.write_text(json.dumps(brief, indent=4), encoding="utf-8")
        report_name = f"Executive Churn Summary JSON ({ds.name})"
    else:
        file_path = out_dir / f"churn_retention_export_{run.id}_{suffix}.csv"
        rows = (
            db.query(ModelPrediction, RetentionTracking)
            .outerjoin(RetentionTracking, RetentionTracking.prediction_id == ModelPrediction.id)
            .filter(ModelPrediction.training_run_id == run.id)
            .all()
        )
        export_rows = []
        for mp, rt in rows:
            expl = mp.prediction_explanation or {}
            mc = float(rt.monthly_charges) if rt else float(expl.get("monthly_charges", 0.0) or 0.0)
            rar = float(expl.get("expected_revenue_at_risk", round(mc * float(mp.churn_probability), 2)))
            status_val = rt.retention_status if rt else "pending"
            export_rows.append({
                "customer_id": mp.customer_id,
                "risk_level": mp.risk_level,
                "churn_probability": round(float(mp.churn_probability), 4),
                "predicted_churn": mp.predicted_churn,
                "monthly_charges": round(mc, 2),
                "expected_revenue_at_risk": round(rar, 2),
                "retention_status": CANONICAL_TO_DISPLAY.get(status_val, status_val),
                "monthly_revenue_saved": float(rt.monthly_revenue_saved) if rt else 0.0,
                "annual_revenue_saved": float(rt.annual_revenue_saved) if rt else 0.0,
            })
        export_rows.sort(key=lambda r: r["expected_revenue_at_risk"], reverse=True)
        with file_path.open("w", newline="", encoding="utf-8") as fh:
            fieldnames = list(export_rows[0].keys()) if export_rows else [
                "customer_id", "risk_level", "churn_probability", "predicted_churn",
                "monthly_charges", "expected_revenue_at_risk", "retention_status",
                "monthly_revenue_saved", "annual_revenue_saved",
            ]
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(export_rows)
        report_name = f"Customer Risk & Retention Export CSV ({ds.name})"

    reg = register_generated_report(ds.id, report_name, req.report_format, file_path, db=db)
    db.commit()
    assert reg is not None

    return {
        "message": "Report generated successfully",
        "report": {
            "id": str(reg.id),
            "dataset_id": str(reg.dataset_id),
            "report_name": reg.report_name,
            "report_type": reg.report_type,
            "file_size_bytes": reg.file_size_bytes,
            "download_url": f"/reports/download/{reg.id}",
            "created_at": reg.created_at.isoformat() if reg.created_at else None,
        },
    }


@router.get("/download/{report_id}")
def download_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    rep_uuid = parse_uuid(report_id, "report_id")
    rep = db.query(GeneratedReport).filter(GeneratedReport.id == rep_uuid).first()
    if not rep:
        raise HTTPException(404, "Report not found")

    ds = db.query(Dataset).filter(Dataset.id == rep.dataset_id).first()
    if not ds:
        raise HTTPException(404, "Dataset not found")
    enforce_company_access(current_user, ds.company_id)

    resolved_path = (BASE_DIR / rep.file_path).resolve()
    if BASE_DIR.resolve() not in resolved_path.parents or not resolved_path.exists():
        raise HTTPException(404, "Report file is missing from storage")

    media_map = {
        "csv": "text/csv",
        "pdf": "application/pdf",
        "json": "application/json",
    }
    return FileResponse(
        path=str(resolved_path),
        filename=resolved_path.name,
        media_type=media_map.get(rep.report_type, "application/octet-stream"),
    )
