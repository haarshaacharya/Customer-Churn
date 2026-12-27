from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.deps import (
    enforce_company_access,
    get_current_user,
    parse_uuid,
    require_roles,
    resolve_target_company_id,
)
from backend.app.core.logging_config import logger
from backend.app.database import get_db
from backend.app.db_models.dataset import Dataset
from backend.app.db_models.dataset_validation_report import DatasetValidationReport
from backend.app.db_models.user import User
from src.preprocessing.clean import clean_dataset
from src.preprocessing.eda import compute_eda_summary
from src.preprocessing.validate import (
    BANK_REQUIRED_COLUMNS,
    TELCO_REQUIRED_COLUMNS,
    detect_columns,
    read_csv_with_fallback,
    validate_csv,
)

router = APIRouter(prefix="/datasets", tags=["Dataset Upload"])

BASE_DIR = Path(__file__).resolve().parents[3]
UPLOAD_DIR = BASE_DIR / "data" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR = BASE_DIR / "data" / "processed"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = get_settings().max_upload_size_bytes

PRELOADED_DATASETS = {
    "telco": BASE_DIR / "data" / "raw" / "Telco-Customer-Churn.csv",
    "bank": BASE_DIR / "data" / "raw" / "Bank-Customer-Churn.csv",
}

FALLBACK_TELCO_SAMPLE = UPLOAD_DIR / "Telco-Customer-Churn.csv"


def _resolve_preloaded_path(dataset_name: str) -> Path | None:
    if dataset_name not in PRELOADED_DATASETS:
        return None
    primary = PRELOADED_DATASETS[dataset_name]
    if primary.exists():
        return primary
    if dataset_name == "telco" and FALLBACK_TELCO_SAMPLE.exists():
        return FALLBACK_TELCO_SAMPLE
    return primary


def _serialize_dataset(ds: Dataset, latest_val: DatasetValidationReport | None = None) -> dict[str, Any]:
    cleaning_summary = None
    if ds.cleaning_report_path:
        cp = Path(ds.cleaning_report_path)
        if not cp.is_absolute():
            cp = BASE_DIR / cp
        if cp.exists():
            try:
                cleaning_summary = json.loads(cp.read_text(encoding="utf-8"))
            except Exception:
                cleaning_summary = None

    return {
        "id": str(ds.id),
        "company_id": str(ds.company_id) if ds.company_id else None,
        "uploaded_by": str(ds.uploaded_by) if ds.uploaded_by else None,
        "name": ds.name,
        "dataset_type": ds.dataset_type,
        "source_type": ds.source_type,
        "original_filename": ds.original_filename,
        "row_count": ds.row_count,
        "column_count": ds.column_count,
        "file_size_bytes": ds.file_size_bytes,
        "status": ds.status,
        "created_at": ds.created_at.isoformat() if ds.created_at else None,
        "updated_at": ds.updated_at.isoformat() if ds.updated_at else None,
        "validation_summary": {
            "id": str(latest_val.id),
            "validation_status": latest_val.validation_status,
            "total_rows": latest_val.total_rows,
            "total_columns": latest_val.total_columns,
            "missing_values_count": latest_val.missing_values_count,
            "duplicate_rows_count": latest_val.duplicate_rows_count,
            "invalid_values_count": latest_val.invalid_values_count,
            "invalid_data_types_count": latest_val.invalid_data_types_count,
            "missing_columns_count": latest_val.missing_columns_count,
            "validation_errors": latest_val.validation_errors,
            "validation_warnings": latest_val.validation_warnings,
            "validated_at": latest_val.validated_at.isoformat() if latest_val.validated_at else None,
        } if latest_val else None,
        "cleaning_summary": cleaning_summary,
    }


# --------------------------------------------------
# 1. GET PRELOADED DATASETS
# --------------------------------------------------
@router.get("/preloaded")
def get_preloaded_datasets(
    current_user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for name in PRELOADED_DATASETS:
        resolved = _resolve_preloaded_path(name)
        items.append({
            "name": name,
            "available": bool(resolved and resolved.exists()),
            "filename": resolved.name if resolved else None,
        })
    return items


# --------------------------------------------------
# 2. SELECT PRELOADED DATASET
# --------------------------------------------------
@router.post("/preloaded/{dataset_name}")
def select_preloaded_dataset(
    dataset_name: str,
    company_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(require_roles("platform_super_admin", "company_admin", "data_analyst")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if dataset_name not in PRELOADED_DATASETS:
        raise HTTPException(404, "Dataset not found")

    path = _resolve_preloaded_path(dataset_name)
    if not path or not path.exists():
        raise HTTPException(404, "Dataset file is not available")

    target_company_id = resolve_target_company_id(current_user, company_id)
    inferred_type = "telco_churn" if dataset_name == "telco" else "bank_churn"

    validation_report, _ = validate_csv(str(path), dataset_type=inferred_type, require_target=True)
    if validation_report["validation_status"] != "passed":
        raise HTTPException(
            422,
            detail={
                "message": "Dataset validation failed",
                "validation_report": validation_report,
            },
        )

    run_prefix = uuid.uuid4().hex
    cleaning_output = REPORT_DIR / f"{run_prefix}_{dataset_name}_cleaned.csv"
    cleaning_report = clean_dataset(
        str(path),
        output_path=cleaning_output,
        id_column=validation_report.get("id_column"),
        target_column=validation_report.get("target_column"),
        revenue_column=validation_report.get("revenue_column"),
    )

    validation_log_path = REPORT_DIR / f"{run_prefix}_{dataset_name}_validation.json"
    validation_log_path.write_text(json.dumps(validation_report, indent=4, default=str), encoding="utf-8")

    cleaned_relative_path = cleaning_output.relative_to(BASE_DIR).as_posix()
    report_relative_path = Path(cleaning_report["report_file"]).relative_to(BASE_DIR).as_posix()

    ds = Dataset(
        id=uuid.uuid4(),
        company_id=target_company_id,
        uploaded_by=current_user.id,
        name=path.name,
        dataset_type=inferred_type,
        source_type="preloaded",
        original_filename=path.name,
        storage_path=path.relative_to(BASE_DIR).as_posix(),
        row_count=validation_report.get("total_rows", 0),
        column_count=validation_report.get("total_columns", 0),
        file_size_bytes=path.stat().st_size,
        status="ready",
        cleaned_storage_path=cleaned_relative_path,
        cleaning_report_path=report_relative_path,
    )
    db.add(ds)
    db.flush()

    val_row = DatasetValidationReport(
        id=uuid.uuid4(),
        dataset_id=ds.id,
        validation_status=validation_report["validation_status"],
        total_rows=validation_report.get("total_rows", 0),
        total_columns=validation_report.get("total_columns", 0),
        missing_values_count=validation_report.get("missing_values", 0),
        duplicate_rows_count=validation_report.get("duplicate_rows", 0),
        invalid_values_count=validation_report.get("invalid_values", 0),
        invalid_data_types_count=validation_report.get("invalid_data_types", 0),
        missing_columns_count=len(validation_report.get("missing_required_columns", [])),
        validation_errors=validation_report.get("validation_errors", []),
        validation_warnings=validation_report.get("validation_warnings", []),
    )
    db.add(val_row)
    db.commit()
    db.refresh(ds)

    return {
        "message": "Preloaded dataset registered successfully",
        "dataset_id": str(ds.id),
        "dataset": dataset_name,
        "validation_log": f"/datasets/validation-log/{validation_log_path.name}",
        "validation": validation_report,
        "cleaning": cleaning_report,
    }


# --------------------------------------------------
# 3. DOWNLOAD SAMPLE CSV
# --------------------------------------------------
@router.get("/sample")
def download_sample_csv(
    current_user: User = Depends(get_current_user),
) -> FileResponse:
    sample_path = _resolve_preloaded_path("telco")
    if not sample_path or not sample_path.exists():
        raise HTTPException(404, "Sample CSV file is not available")

    return FileResponse(
        path=str(sample_path),
        filename="sample_customer_churn.csv",
        media_type="text/csv",
    )


# --------------------------------------------------
# 4. DOWNLOAD VALIDATION ERROR LOG
# --------------------------------------------------
@router.get("/validation-log/{filename}")
def download_validation_log(
    filename: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    safe_filename = Path(filename).name
    if safe_filename != filename or not safe_filename.endswith("_validation.json"):
        raise HTTPException(400, "Invalid validation log filename")

    log_path = (REPORT_DIR / safe_filename).resolve()
    if REPORT_DIR.resolve() not in log_path.parents or not log_path.exists():
        raise HTTPException(404, "Validation log not found")

    # Enforce company isolation using dataset upload stem prefix when linked
    stem_prefix = safe_filename.removesuffix("_validation.json")
    if current_user.role != "platform_super_admin":
        matching_ds = (
            db.query(Dataset)
            .filter(Dataset.storage_path.like(f"%{stem_prefix}%"))
            .first()
        )
        if matching_ds:
            enforce_company_access(current_user, matching_ds.company_id)

    return FileResponse(
        path=str(log_path),
        filename=safe_filename,
        media_type="application/json",
    )


# --------------------------------------------------
# 5. INSPECT CSV COLUMNS BEFORE MAPPING (WIZARD STEP 2)
# --------------------------------------------------
@router.post("/inspect-columns")
async def inspect_csv_columns(
    file: UploadFile = File(...),
    dataset_type: str = Form(default="auto"),
    current_user: User = Depends(require_roles("platform_super_admin", "company_admin", "data_analyst")),
) -> dict[str, Any]:
    if not file.filename or Path(file.filename).suffix.lower() != ".csv":
        raise HTTPException(400, "Only CSV files are allowed")

    temp_name = f"inspect_{uuid.uuid4().hex}_{Path(file.filename).name}"
    temp_path = UPLOAD_DIR / temp_name
    size = 0
    try:
        with temp_path.open("wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_FILE_SIZE:
                    raise HTTPException(413, "File exceeds maximum upload limit")
                out.write(chunk)
        if size == 0:
            raise HTTPException(400, "Uploaded CSV file is empty")

        df, encoding = read_csv_with_fallback(temp_path)
        df.columns = df.columns.astype(str).str.strip()
        columns = [str(c) for c in df.columns]

        telco_detected = detect_columns(columns, TELCO_REQUIRED_COLUMNS)
        bank_detected = detect_columns(columns, BANK_REQUIRED_COLUMNS)
        inferred = "telco_churn" if len(telco_detected) >= 10 else ("bank_churn" if len(bank_detected) >= 7 else "custom_churn")

        return {
            "filename": Path(file.filename).name,
            "encoding": encoding,
            "row_count": int(len(df)),
            "columns": columns,
            "inferred_dataset_type": inferred if dataset_type == "auto" else dataset_type,
            "telco_detected_mapping": telco_detected,
            "bank_detected_mapping": bank_detected,
            "telco_required_columns": TELCO_REQUIRED_COLUMNS,
            "bank_required_columns": BANK_REQUIRED_COLUMNS,
            "preview_rows": df.head(5).fillna("").to_dict(orient="records"),
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(400, f"Unable to inspect CSV file: {exc}")
    finally:
        await file.close()
        temp_path.unlink(missing_ok=True)


# --------------------------------------------------
# 6. UPLOAD CSV WITH MAPPING AND SAFE AUTO-FIX
# --------------------------------------------------
@router.post("/upload")
async def upload_csv(
    file: UploadFile = File(...),
    custom_mapping: str = Form(default="{}"),
    auto_fix: bool = Form(default=True),
    dataset_type: str = Form(default="auto"),
    require_target: bool = Form(default=True),
    company_id: uuid.UUID | None = Form(default=None),
    current_user: User = Depends(require_roles("platform_super_admin", "company_admin", "data_analyst")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if not file.filename or Path(file.filename).suffix.lower() != ".csv":
        raise HTTPException(400, "Only CSV files are allowed")

    target_company_id = resolve_target_company_id(current_user, company_id)

    try:
        mapping = json.loads(custom_mapping)
        if not isinstance(mapping, dict):
            raise ValueError("Custom mapping must be a JSON object")
    except (json.JSONDecodeError, ValueError):
        raise HTTPException(400, "Invalid custom column mapping JSON")

    safe_name = Path(file.filename).name
    unique_name = f"{uuid.uuid4().hex}_{safe_name}"
    destination = UPLOAD_DIR / unique_name

    size = 0
    try:
        with destination.open("wb") as output:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_FILE_SIZE:
                    raise HTTPException(413, "File exceeds 50 MB limit")
                output.write(chunk)
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

    relative_path = destination.relative_to(BASE_DIR).as_posix()
    validation_path = REPORT_DIR / f"{destination.stem}_validation.json"

    try:
        validation_report, validated_df = validate_csv(
            str(destination),
            custom_mapping=mapping,
            dataset_type=dataset_type,
            require_target=require_target,
        )
        validation_path.write_text(json.dumps(validation_report, indent=4, default=str), encoding="utf-8")

        ds = Dataset(
            id=uuid.uuid4(),
            company_id=target_company_id,
            uploaded_by=current_user.id,
            name=safe_name,
            dataset_type=validation_report.get("dataset_type", "custom_churn"),
            source_type="uploaded",
            original_filename=safe_name,
            storage_path=relative_path,
            row_count=validation_report.get("total_rows", 0),
            column_count=validation_report.get("total_columns", 0),
            file_size_bytes=size,
            status="uploaded",
        )
        db.add(ds)
        db.flush()

        val_row = DatasetValidationReport(
            id=uuid.uuid4(),
            dataset_id=ds.id,
            validation_status=validation_report.get("validation_status", "failed"),
            total_rows=validation_report.get("total_rows", 0),
            total_columns=validation_report.get("total_columns", 0),
            missing_values_count=validation_report.get("missing_values", 0),
            duplicate_rows_count=validation_report.get("duplicate_rows", 0),
            invalid_values_count=validation_report.get("invalid_values", 0),
            invalid_data_types_count=validation_report.get("invalid_data_types", 0),
            missing_columns_count=len(validation_report.get("missing_required_columns", [])),
            validation_errors=validation_report.get("validation_errors", []),
            validation_warnings=validation_report.get("validation_warnings", []),
        )
        db.add(val_row)
        db.commit()
        db.refresh(ds)

        # Never bypass structural validation failures (empty file, unreadable CSV, missing required columns, invalid target)
        structural_failure = (
            validated_df is None
            or validation_report.get("total_rows", 0) == 0
            or bool(validation_report.get("missing_required_columns"))
            or validation_report.get("invalid_target_values", 0) > 0
            or validation_report.get("invalid_customer_ids", 0) > 0
        )

        if structural_failure or (validation_report["validation_status"] != "passed" and not auto_fix):
            ds.status = "validation_failed"
            db.commit()
            raise HTTPException(
                422,
                detail={
                    "message": "CSV validation failed",
                    "dataset_id": str(ds.id),
                    "validation": validation_report,
                    "validation_log": f"/datasets/validation-log/{validation_path.name}",
                },
            )

        if auto_fix:
            mapped_path = REPORT_DIR / f"{destination.stem}_mapped.csv"
            validated_df.to_csv(mapped_path, index=False)
            cleaning_input = mapped_path
        else:
            cleaning_input = destination

        cleaned_path = REPORT_DIR / f"{destination.stem}_cleaned.csv"
        cleaning_report = clean_dataset(
            str(cleaning_input),
            output_path=cleaned_path,
            id_column=validation_report.get("id_column"),
            target_column=validation_report.get("target_column"),
            revenue_column=validation_report.get("revenue_column"),
        )

        final_validation, _ = validate_csv(
            str(cleaned_path),
            dataset_type=validation_report.get("dataset_type", "auto"),
            require_target=require_target,
            id_column=validation_report.get("id_column"),
            target_column=validation_report.get("target_column"),
            revenue_column=validation_report.get("revenue_column"),
        )

        cleaned_relative_path = cleaned_path.relative_to(BASE_DIR).as_posix()
        cleaning_report_relative_path = Path(cleaning_report["report_file"]).relative_to(BASE_DIR).as_posix()

        ds.cleaned_storage_path = cleaned_relative_path
        ds.cleaning_report_path = cleaning_report_relative_path
        ds.row_count = final_validation.get("total_rows", ds.row_count)
        ds.status = "ready" if final_validation.get("validation_status") == "passed" else "validation_failed"
        db.commit()

        if ds.status != "ready":
            raise HTTPException(
                422,
                detail={
                    "message": "CSV validation failed after cleaning",
                    "dataset_id": str(ds.id),
                    "validation": final_validation,
                    "validation_log": f"/datasets/validation-log/{validation_path.name}",
                },
            )

        return {
            "message": "CSV uploaded and processed successfully",
            "dataset_id": str(ds.id),
            "filename": safe_name,
            "file_size_bytes": size,
            "validation_log": f"/datasets/validation-log/{validation_path.name}",
            "validation": validation_report,
            "final_validation": final_validation,
            "cleaning": cleaning_report,
            "auto_fix_enabled": auto_fix,
        }
    except HTTPException:
        raise
    except Exception as error:
        logger.exception("Dataset upload processing failed", extra={"user_id": str(current_user.id)})
        raise HTTPException(500, detail="Dataset processing failed due to an internal error.")


# --------------------------------------------------
# 7. LIST DATASETS (COMPANY-SCOPED, PAGINATED)
# --------------------------------------------------
@router.get("")
def list_datasets(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    company_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    query = db.query(Dataset)
    if current_user.role == "platform_super_admin":
        if company_id is not None:
            query = query.filter(Dataset.company_id == company_id)
    else:
        query = query.filter(Dataset.company_id == current_user.company_id)

    total = query.count()
    datasets = (
        query.order_by(Dataset.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    items = []
    for ds in datasets:
        latest_val = (
            db.query(DatasetValidationReport)
            .filter(DatasetValidationReport.dataset_id == ds.id)
            .order_by(DatasetValidationReport.validated_at.desc())
            .first()
        )
        items.append(_serialize_dataset(ds, latest_val))

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": items,
    }


# --------------------------------------------------
# 8. DATASET DETAILS, PREVIEW, DATA HEALTH, EDA & DELETE
# --------------------------------------------------
def _get_authorized_dataset(db: Session, dataset_id: str, current_user: User) -> Dataset:
    ds_uuid = parse_uuid(dataset_id, "dataset_id")
    ds = db.query(Dataset).filter(Dataset.id == ds_uuid).first()
    if not ds:
        raise HTTPException(404, "Dataset not found")
    enforce_company_access(current_user, ds.company_id)
    return ds


@router.get("/{dataset_id}")
def get_dataset_detail(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ds = _get_authorized_dataset(db, dataset_id, current_user)
    latest_val = (
        db.query(DatasetValidationReport)
        .filter(DatasetValidationReport.dataset_id == ds.id)
        .order_by(DatasetValidationReport.validated_at.desc())
        .first()
    )
    return _serialize_dataset(ds, latest_val)


@router.get("/{dataset_id}/preview")
def preview_dataset(
    dataset_id: str,
    limit: int = Query(default=25, ge=1, le=100),
    source: str = Query(default="cleaned"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ds = _get_authorized_dataset(db, dataset_id, current_user)
    rel_path = ds.cleaned_storage_path if (source == "cleaned" and ds.cleaned_storage_path) else ds.storage_path
    file_path = Path(rel_path)
    if not file_path.is_absolute():
        file_path = BASE_DIR / file_path
    if not file_path.exists():
        raise HTTPException(404, "Dataset file not found on disk")

    df, _ = read_csv_with_fallback(file_path)
    preview_df = df.head(limit).where(pd.notna(df.head(limit)), None)
    return {
        "dataset_id": str(ds.id),
        "source": "cleaned" if (source == "cleaned" and ds.cleaned_storage_path) else "original",
        "total_rows": int(len(df)),
        "columns": [str(c) for c in df.columns],
        "rows": preview_df.to_dict(orient="records"),
    }


@router.get("/{dataset_id}/health")
def get_dataset_health(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ds = _get_authorized_dataset(db, dataset_id, current_user)
    latest_val = (
        db.query(DatasetValidationReport)
        .filter(DatasetValidationReport.dataset_id == ds.id)
        .order_by(DatasetValidationReport.validated_at.desc())
        .first()
    )

    storage_file = BASE_DIR / ds.storage_path
    stem = storage_file.stem
    val_json_file = REPORT_DIR / f"{stem}_validation.json"
    validation_detail = None
    if val_json_file.exists():
        try:
            validation_detail = json.loads(val_json_file.read_text(encoding="utf-8"))
        except Exception:
            validation_detail = None

    cleaning_detail = None
    if ds.cleaning_report_path:
        cp = BASE_DIR / ds.cleaning_report_path
        if cp.exists():
            try:
                cleaning_detail = json.loads(cp.read_text(encoding="utf-8"))
            except Exception:
                cleaning_detail = None

    return {
        "dataset": _serialize_dataset(ds, latest_val),
        "validation_detail": validation_detail,
        "cleaning_detail": cleaning_detail,
        "validation_log_url": f"/datasets/validation-log/{val_json_file.name}" if val_json_file.exists() else None,
    }


@router.get("/{dataset_id}/eda")
def get_dataset_eda(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ds = _get_authorized_dataset(db, dataset_id, current_user)
    rel_path = ds.cleaned_storage_path or ds.storage_path
    target_path = BASE_DIR / rel_path
    if not target_path.exists():
        raise HTTPException(404, "Dataset file not found")
    return compute_eda_summary(target_path)


@router.post("/{dataset_id}/clean")
def clean_existing_dataset(
    dataset_id: str,
    impute_missing_features: bool = Query(default=False),
    current_user: User = Depends(require_roles("platform_super_admin", "company_admin", "data_analyst")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ds = _get_authorized_dataset(db, dataset_id, current_user)
    source_path = BASE_DIR / ds.storage_path
    if not source_path.exists():
        raise HTTPException(404, "Original dataset file missing")

    cleaned_out = REPORT_DIR / f"{source_path.stem}_cleaned.csv"
    report = clean_dataset(
        source_path,
        output_path=cleaned_out,
        impute_missing_features=impute_missing_features,
    )
    ds.cleaned_storage_path = cleaned_out.relative_to(BASE_DIR).as_posix()
    ds.cleaning_report_path = Path(report["report_file"]).relative_to(BASE_DIR).as_posix()
    ds.row_count = report["final_rows"]
    ds.status = "ready"
    db.commit()
    return {"message": "Dataset cleaned successfully", "cleaning": report}


@router.delete("/{dataset_id}")
def delete_dataset(
    dataset_id: str,
    current_user: User = Depends(require_roles("platform_super_admin", "company_admin", "data_analyst")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    ds = _get_authorized_dataset(db, dataset_id, current_user)

    # Clean up generated upload/processed files safely only for uploaded files
    if ds.source_type == "uploaded":
        for rel in (ds.storage_path, ds.cleaned_storage_path, ds.cleaning_report_path):
            if rel:
                p = (BASE_DIR / rel).resolve()
                if (UPLOAD_DIR.resolve() in p.parents or REPORT_DIR.resolve() in p.parents) and p.exists():
                    p.unlink(missing_ok=True)

    db.delete(ds)
    db.commit()
    return {"message": "Dataset deleted successfully"}
