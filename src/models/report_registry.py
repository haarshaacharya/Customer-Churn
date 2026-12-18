
from pathlib import Path
from sqlalchemy import text
from src.database import engine
import uuid

BASE_DIR = Path(__file__).resolve().parents[2]


def register_generated_report(dataset_id, report_name, report_type, file_path):
    if report_type not in {"csv", "pdf", "json"}:
        raise ValueError(f"Unsupported report type: {report_type}")

    path = Path(file_path).resolve()

    if not path.exists():
        raise FileNotFoundError(f"Report not found: {path}")

    relative_path = path.relative_to(BASE_DIR).as_posix()

    with engine.begin() as connection:
        result = connection.execute(
            text("""
                INSERT INTO generated_reports (
                    id, dataset_id, report_name, report_type,
                    file_path, file_size_bytes, created_at
                )
                SELECT
                    :id, :dataset_id, :report_name, :report_type,
                    :file_path, :file_size, NOW()
                WHERE NOT EXISTS (
                    SELECT 1 FROM generated_reports
                    WHERE dataset_id = :dataset_id
                      AND file_path = :file_path
                )
            """),
            {
                "id": str(uuid.uuid4()),
                "dataset_id": dataset_id,
                "report_name": report_name,
                "report_type": report_type,
                "file_path": relative_path,
                "file_size": path.stat().st_size
            }
        )

    print(
        "REPORT REGISTERED:" if result.rowcount
        else "REPORT ALREADY EXISTS:",
        report_name
    )
