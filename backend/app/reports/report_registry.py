from __future__ import annotations

import uuid
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.database import SessionLocal, engine
from backend.app.db_models.generated_report import GeneratedReport

BASE_DIR = Path(__file__).resolve().parents[3]


def register_generated_report(
    dataset_id: str | uuid.UUID,
    report_name: str,
    report_type: str,
    file_path: str | Path,
    db: Session | None = None,
) -> GeneratedReport | None:
    if report_type not in {"csv", "pdf", "json"}:
        raise ValueError(f"Unsupported report type: {report_type}")

    path = Path(file_path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"Report not found: {path}")

    relative_path = path.relative_to(BASE_DIR).as_posix()
    file_size = path.stat().st_size
    ds_uuid = uuid.UUID(str(dataset_id))

    own_session = db is None
    session = db or SessionLocal()
    try:
        existing = (
            session.query(GeneratedReport)
            .filter(
                GeneratedReport.dataset_id == ds_uuid,
                GeneratedReport.file_path == relative_path,
            )
            .first()
        )
        if existing:
            existing.report_name = report_name
            existing.report_type = report_type
            existing.file_size_bytes = file_size
            if own_session:
                session.commit()
                session.refresh(existing)
            return existing

        record = GeneratedReport(
            id=uuid.uuid4(),
            dataset_id=ds_uuid,
            report_name=report_name,
            report_type=report_type,
            file_path=relative_path,
            file_size_bytes=file_size,
        )
        session.add(record)
        if own_session:
            session.commit()
            session.refresh(record)
        else:
            session.flush()
        return record
    finally:
        if own_session:
            session.close()
