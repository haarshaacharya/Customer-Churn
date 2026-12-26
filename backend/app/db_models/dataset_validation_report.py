import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    String,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db_models.base import Base


class DatasetValidationReport(Base):
    __tablename__ = "dataset_validation_reports"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )

    dataset_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    validation_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    total_rows: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    total_columns: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    missing_values_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    duplicate_rows_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    invalid_values_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    invalid_data_types_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    missing_columns_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    validation_errors: Mapped[list] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )

    validation_warnings: Mapped[list] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )

    validated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    dataset = relationship(
        "Dataset",
        back_populates="validation_reports",
    )
