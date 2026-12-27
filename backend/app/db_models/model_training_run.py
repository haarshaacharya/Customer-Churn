import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db_models.base import Base


class ModelTrainingRun(Base):
    __tablename__ = "model_training_runs"

    __table_args__ = (
        CheckConstraint(
            "training_status IN ('pending', 'running', 'completed', 'failed')",
            name="ck_training_runs_status",
        ),
        CheckConstraint(
            "accuracy IS NULL OR (accuracy >= 0 AND accuracy <= 1)",
            name="ck_training_runs_accuracy",
        ),
        CheckConstraint(
            "precision_score IS NULL OR (precision_score >= 0 AND precision_score <= 1)",
            name="ck_training_runs_precision",
        ),
        CheckConstraint(
            "recall_score IS NULL OR (recall_score >= 0 AND recall_score <= 1)",
            name="ck_training_runs_recall",
        ),
        CheckConstraint(
            "f1_score IS NULL OR (f1_score >= 0 AND f1_score <= 1)",
            name="ck_training_runs_f1",
        ),
        CheckConstraint(
            "roc_auc IS NULL OR (roc_auc >= 0 AND roc_auc <= 1)",
            name="ck_training_runs_roc_auc",
        ),
    )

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

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    model_name: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
        default="Model Comparison",
        server_default=text("'Model Comparison'"),
    )

    algorithm: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    training_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
        index=True,
    )

    training_parameters: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    training_rows: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    validation_rows: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    test_rows: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    model_file_path: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    accuracy: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    precision_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    recall_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    f1_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    roc_auc: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    confusion_matrix: Mapped[dict | list | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    dataset = relationship(
        "Dataset",
        back_populates="training_runs",
    )

    evaluations = relationship(
        "ModelEvaluation",
        back_populates="training_run",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    predictions = relationship(
        "ModelPrediction",
        back_populates="training_run",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
