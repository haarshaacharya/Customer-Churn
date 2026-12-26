import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Uuid,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db_models.base import Base


class ModelEvaluation(Base):
    __tablename__ = "model_evaluations"

    __table_args__ = (
        UniqueConstraint(
            "training_run_id",
            "model_name",
            "evaluation_type",
            name="uq_model_evaluation_run_model_type",
        ),
        CheckConstraint(
            "evaluation_type IN ('validation', 'test')",
            name="ck_model_evaluation_type",
        ),
        CheckConstraint(
            "accuracy IS NULL OR (accuracy >= 0 AND accuracy <= 1)",
            name="ck_model_evaluations_accuracy",
        ),
        CheckConstraint(
            "precision_score IS NULL OR (precision_score >= 0 AND precision_score <= 1)",
            name="ck_model_evaluations_precision",
        ),
        CheckConstraint(
            "recall_score IS NULL OR (recall_score >= 0 AND recall_score <= 1)",
            name="ck_model_evaluations_recall",
        ),
        CheckConstraint(
            "f1_score IS NULL OR (f1_score >= 0 AND f1_score <= 1)",
            name="ck_model_evaluations_f1",
        ),
        CheckConstraint(
            "roc_auc IS NULL OR (roc_auc >= 0 AND roc_auc <= 1)",
            name="ck_model_evaluations_roc_auc",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )

    training_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("model_training_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    model_name: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
    )

    evaluation_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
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

    classification_report: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    sample_count: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    training_run = relationship(
        "ModelTrainingRun",
        back_populates="evaluations",
    )
