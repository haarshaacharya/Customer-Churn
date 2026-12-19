from fastapi import APIRouter, UploadFile, File, HTTPException, Form
from fastapi.responses import FileResponse
from pathlib import Path
from sqlalchemy import text
import json
import uuid
import pandas as pd

from src.database import engine
from src.preprocessing.validate import validate_csv
from src.preprocessing.clean import clean_dataset


router = APIRouter(prefix="/datasets", tags=["Dataset Upload"])

BASE_DIR = Path(__file__).resolve().parents[2]

UPLOAD_DIR = BASE_DIR / "data/uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

REPORT_DIR = BASE_DIR / "data/processed"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 50 * 1024 * 1024

PRELOADED_DATASETS = {
    "telco": BASE_DIR / "data/raw/Telco-Customer-Churn.csv",
    "bank": BASE_DIR / "data/raw/Bank-Customer-Churn.csv"
}


# --------------------------------------------------
# 1. GET PRELOADED DATASETS
# --------------------------------------------------

@router.get("/preloaded")
def get_preloaded_datasets():

    return [
        {
            "name": name,
            "available": path.exists(),
            "path": str(path)
        }
        for name, path in PRELOADED_DATASETS.items()
    ]


# --------------------------------------------------
# 2. SELECT PRELOADED DATASET
# --------------------------------------------------

@router.post("/preloaded/{dataset_name}")
def select_preloaded_dataset(dataset_name: str):

    if dataset_name not in PRELOADED_DATASETS:
        raise HTTPException(404, "Dataset not found")

    path = PRELOADED_DATASETS[dataset_name]

    if not path.exists():
        raise HTTPException(404, "Dataset file is not available")

    validation_report, _ = validate_csv(str(path))

    if validation_report["validation_status"] != "passed":

        raise HTTPException(
            422,
            detail={
                "message": "Dataset validation failed",
                "validation_report": validation_report
            }
        )

    cleaning_output = REPORT_DIR / f"{dataset_name}_cleaned.csv"

    cleaning_report = clean_dataset(
        str(path),
        output_path=cleaning_output
    )

    cleaned_relative_path = cleaning_output.relative_to(
        BASE_DIR
    ).as_posix()

    report_path = Path(cleaning_report["report_file"])

    report_relative_path = report_path.relative_to(
        BASE_DIR
    ).as_posix()

    dataset_type = (
        "telco_churn" if dataset_name == "telco"
        else "bank_churn"
    )

    with engine.begin() as connection:

        dataset_result = connection.execute(
            text("""
                INSERT INTO datasets (
                    name,
                    dataset_type,
                    source_type,
                    original_filename,
                    storage_path,
                    row_count,
                    column_count,
                    file_size_bytes,
                    status,
                    cleaned_storage_path,
                    cleaning_report_path
                )
                VALUES (
                    :name,
                    :dataset_type,
                    'preloaded',
                    :filename,
                    :storage_path,
                    :rows,
                    :columns,
                    :file_size,
                    'ready',
                    :cleaned_path,
                    :report_path
                )
                RETURNING id
            """),
            {
                "name": path.name,
                "dataset_type": dataset_type,
                "filename": path.name,
                "storage_path": path.relative_to(BASE_DIR).as_posix(),
                "rows": validation_report.get("total_rows", 0),
                "columns": validation_report.get("total_columns", 0),
                "file_size": path.stat().st_size,
                "cleaned_path": cleaned_relative_path,
                "report_path": report_relative_path
            }
        )

        dataset_id = dataset_result.scalar_one()

        connection.execute(
            text("""
                INSERT INTO dataset_validation_reports (
                    dataset_id,
                    validation_status,
                    total_rows,
                    total_columns,
                    missing_values_count,
                    duplicate_rows_count,
                    invalid_values_count,
                    invalid_data_types_count,
                    missing_columns_count,
                    validation_errors,
                    validation_warnings,
                    validated_at
                )
                VALUES (
                    :dataset_id,
                    :validation_status,
                    :rows,
                    :columns,
                    :missing,
                    :duplicates,
                    :invalid,
                    :invalid_types,
                    :missing_columns,
                    :errors,
                    :warnings,
                    CURRENT_TIMESTAMP
                )
            """),
            {
                "dataset_id": dataset_id,
                "validation_status": validation_report["validation_status"],
                "rows": validation_report.get("total_rows", 0),
                "columns": validation_report.get("total_columns", 0),
                "missing": validation_report.get("missing_values", 0),
                "duplicates": validation_report.get("duplicate_rows", 0),
                "invalid": validation_report.get("invalid_values", 0),
                "invalid_types": validation_report.get("invalid_data_types", 0),
                "missing_columns": len(
                    validation_report.get("missing_required_columns", [])
                ),
                "errors": json.dumps(
                    validation_report.get("validation_errors", [])
                ),
                "warnings": json.dumps(
                    validation_report.get("validation_warnings", [])
                )
            }
        )

    return {
        "message": "Preloaded dataset registered successfully",
        "dataset_id": str(dataset_id),
        "dataset": dataset_name,
        "validation": validation_report,
        "cleaning": cleaning_report
    }


# --------------------------------------------------
# 3. DOWNLOAD SAMPLE CSV
# --------------------------------------------------

@router.get("/sample")
def download_sample_csv():

    sample_path = PRELOADED_DATASETS["telco"]

    if not sample_path.exists():
        raise HTTPException(
            404,
            "Sample CSV file is not available"
        )

    return FileResponse(
        path=str(sample_path),
        filename="sample_customer_churn.csv",
        media_type="text/csv"
    )


# --------------------------------------------------
# 4. DOWNLOAD VALIDATION ERROR LOG
# --------------------------------------------------

@router.get("/validation-log/{filename}")
def download_validation_log(filename: str):

    safe_filename = Path(filename).name

    if safe_filename != filename:
        raise HTTPException(400, "Invalid filename")

    if not safe_filename.endswith("_validation.json"):
        raise HTTPException(400, "Invalid validation log filename")

    log_path = REPORT_DIR / safe_filename

    if not log_path.exists():
        raise HTTPException(404, "Validation log not found")

    return FileResponse(
        path=str(log_path),
        filename=safe_filename,
        media_type="application/json"
    )


# --------------------------------------------------
# 5. UPLOAD CSV WITH MAPPING AND AUTO-FIX
# --------------------------------------------------

@router.post("/upload")
async def upload_csv(
    file: UploadFile = File(...),
    custom_mapping: str = Form(default="{}"),
    auto_fix: bool = Form(default=True)
):

    if not file.filename or Path(file.filename).suffix.lower() != ".csv":
        raise HTTPException(400, "Only CSV files are allowed")

    try:
        mapping = json.loads(custom_mapping)

        if not isinstance(mapping, dict):
            raise ValueError("Custom mapping must be a JSON object")

    except (json.JSONDecodeError, ValueError):
        raise HTTPException(
            400,
            "Invalid custom column mapping JSON"
        )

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
                    raise HTTPException(
                        413,
                        "File exceeds 50 MB limit"
                    )

                output.write(chunk)

    except Exception:

        destination.unlink(missing_ok=True)
        raise

    finally:
        await file.close()

    relative_path = destination.relative_to(
        BASE_DIR
    ).as_posix()

    validation_path = REPORT_DIR / (
        f"{destination.stem}_validation.json"
    )

    try:

        # Validate uploaded CSV
        validation_report, validated_df = validate_csv(
            str(destination),
            custom_mapping=mapping
        )

        # Save validation report
        with validation_path.open(
            "w",
            encoding="utf-8"
        ) as output:

            json.dump(
                validation_report,
                output,
                indent=4,
                default=str
            )

        # Register dataset in PostgreSQL
        with engine.begin() as connection:

            dataset_result = connection.execute(
                text("""
                    INSERT INTO datasets (
                        name,
                        dataset_type,
                        source_type,
                        original_filename,
                        storage_path,
                        row_count,
                        column_count,
                        file_size_bytes,
                        status
                    )
                    VALUES (
                        :name,
                        :dataset_type,
                        :source_type,
                        :original_filename,
                        :storage_path,
                        :row_count,
                        :column_count,
                        :file_size_bytes,
                        :status
                    )
                    RETURNING id
                """),
                {
                    "name": safe_name,
                    "dataset_type": "custom",
                    "source_type": "uploaded",
                    "original_filename": safe_name,
                    "storage_path": relative_path,
                    "row_count": validation_report.get("total_rows", 0),
                    "column_count": validation_report.get("total_columns", 0),
                    "file_size_bytes": size,
                    "status": "uploaded"
                }
            )

            dataset_id = dataset_result.scalar_one()

            connection.execute(
                text("""
                    INSERT INTO dataset_validation_reports (
                        dataset_id,
                        validation_status,
                        total_rows,
                        total_columns,
                        missing_values_count,
                        duplicate_rows_count,
                        invalid_values_count,
                        invalid_data_types_count,
                        missing_columns_count,
                        validation_errors,
                        validation_warnings,
                        validated_at
                    )
                    VALUES (
                        :dataset_id,
                        :validation_status,
                        :total_rows,
                        :total_columns,
                        :missing_values,
                        :duplicates,
                        :invalid_values,
                        :invalid_types,
                        :missing_columns,
                        :validation_errors,
                        :validation_warnings,
                        CURRENT_TIMESTAMP
                    )
                """),
                {
                    "dataset_id": dataset_id,
                    "validation_status": validation_report.get(
                        "validation_status", "failed"
                    ),
                    "total_rows": validation_report.get("total_rows", 0),
                    "total_columns": validation_report.get("total_columns", 0),
                    "missing_values": validation_report.get("missing_values", 0),
                    "duplicates": validation_report.get("duplicate_rows", 0),
                    "invalid_values": validation_report.get("invalid_values", 0),
                    "invalid_types": validation_report.get("invalid_data_types", 0),
                    "missing_columns": len(
                        validation_report.get("missing_required_columns", [])
                    ),
                    "validation_errors": json.dumps(
                        validation_report.get("validation_errors", [])
                    ),
                    "validation_warnings": json.dumps(
                        validation_report.get("validation_warnings", [])
                    )
                }
            )

        # Stop if validation fails and auto-fix is disabled
        if (
            validation_report["validation_status"] != "passed"
            and not auto_fix
        ):

            raise HTTPException(
                422,
                detail={
                    "message": "CSV validation failed",
                    "dataset_id": str(dataset_id),
                    "validation": validation_report,
                    "validation_log": (
                        f"/datasets/validation-log/{validation_path.name}"
                    )
                }
            )

        if validated_df is None:

            raise HTTPException(
                422,
                detail={
                    "message": "CSV could not be processed",
                    "validation": validation_report
                }
            )

        # Auto-fix: save mapped dataframe to temporary CSV
        if auto_fix:

            mapped_path = REPORT_DIR / (
                f"{destination.stem}_mapped.csv"
            )

            validated_df.to_csv(
                mapped_path,
                index=False
            )

            cleaning_input = mapped_path

        else:
            cleaning_input = destination

        # Generate cleaned dataset
        cleaned_path = REPORT_DIR / (
            f"{destination.stem}_cleaned.csv"
        )

        cleaning_report = clean_dataset(
            str(cleaning_input),
            output_path=cleaned_path
        )

        # Revalidate cleaned dataset
        final_validation, _ = validate_csv(
            str(cleaned_path)
        )

        cleaned_relative_path = cleaned_path.relative_to(
            BASE_DIR
        ).as_posix()

        cleaning_report_path = Path(
            cleaning_report["report_file"]
        )

        cleaning_report_relative_path = (
            cleaning_report_path.relative_to(BASE_DIR).as_posix()
        )

        # Update dataset status
        with engine.begin() as connection:

            connection.execute(
                text("""
                    UPDATE datasets
                    SET cleaned_storage_path = :cleaned_path,
                        cleaning_report_path = :report_path,
                        status = 'ready',
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = :dataset_id
                """),
                {
                    "cleaned_path": cleaned_relative_path,
                    "report_path": cleaning_report_relative_path,
                    "dataset_id": dataset_id
                }
            )

        return {
            "message": "CSV uploaded and processed successfully",
            "dataset_id": str(dataset_id),
            "filename": safe_name,
            "file_size_bytes": size,
            "original_file": relative_path,
            "cleaned_file": cleaned_relative_path,
            "cleaning_report_file": cleaning_report_relative_path,
            "validation_log": (
                f"/datasets/validation-log/{validation_path.name}"
            ),
            "validation": validation_report,
            "final_validation": final_validation,
            "cleaning": cleaning_report,
            "auto_fix_enabled": auto_fix
        }

    except HTTPException:
        raise

    except Exception as error:

        raise HTTPException(
            500,
            detail=f"Dataset processing failed: {str(error)}"
        )