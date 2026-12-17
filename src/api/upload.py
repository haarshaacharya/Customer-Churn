
from fastapi import APIRouter, UploadFile, File, HTTPException
from pathlib import Path
import json

from src.preprocessing.validate import validate_csv
from src.preprocessing.clean import clean_dataset

router = APIRouter(prefix="/datasets", tags=["Dataset Upload"])

UPLOAD_DIR = Path("data/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 50 * 1024 * 1024

PRELOADED_DATASETS = {
    "telco": Path("data/raw/Telco-Customer-Churn.csv"),
    "bank": Path("data/raw/Bank-Customer-Churn.csv")
}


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

    cleaning_report = clean_dataset(str(path))

    return {
        "message": "Dataset selected, validated and cleaned successfully",
        "dataset": dataset_name,
        "validation": validation_report,
        "cleaning": cleaning_report
    }


@router.post("/upload")
async def upload_csv(file: UploadFile = File(...)):
    if not file.filename or Path(file.filename).suffix.lower() != ".csv":
        raise HTTPException(400, "Only CSV files are allowed")

    safe_name = Path(file.filename).name
    destination = UPLOAD_DIR / safe_name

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

    # Step 2: Validate uploaded CSV
    validation_report, _ = validate_csv(str(destination))

    report_path = Path("data/processed/validation_report.json")
    report_path.parent.mkdir(parents=True, exist_ok=True)

    with report_path.open("w", encoding="utf-8") as output:
        json.dump(validation_report, output, indent=4, default=str)

    if validation_report["validation_status"] != "passed":
        raise HTTPException(
            422,
            detail={
                "message": "CSV validation failed. Cleaning was not started.",
                "validation": validation_report
            }
        )

    # Step 3: Clean validated CSV
    cleaning_report = clean_dataset(str(destination))

    return {
        "message": "CSV uploaded, validated and cleaned successfully",
        "filename": safe_name,
        "file_size_bytes": size,
        "validation": validation_report,
        "cleaning": cleaning_report
    }
