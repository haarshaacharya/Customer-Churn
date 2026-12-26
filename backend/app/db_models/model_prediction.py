import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    UniqueConstraint,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import mapped_column, relationship

from backend.app.db_models.base import Base


class ModelPrediction(Base):
    __tablename__ = "model_predictions"

    __table_args__ = (
        UniqueConstraint(
            "training_run_id",
            "customer_id",
            name="uq_model_predictions_training_run_customer",
        ),
        CheckConstraint(
            "churn_probability >= 0 AND churn_probability <= 1",
            name="ck_model_predictions_probability_range",
        ),
        Index(
            "ix_model_predictions_training_run_customer",
            "training_run_id",
            "customer_id",
        ),
    )

    id = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )

    training_run_id = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("model_training_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    customer_id = mapped_column(
        String(255),
        nullable=False,
    )

    churn_probability = mapped_column(
        Float,
        nullable=False,
    )

    risk_level = mapped_column(
        String(50),
        nullable=False,
    )

    predicted_churn = mapped_column(
        Boolean,
        nullable=False,
    )

    prediction_explanation = mapped_column(
        JSONB,
        nullable=True,
    )

    created_at = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    training_run = relationship(
        "ModelTrainingRun",
        back_populates="predictions",
    )

    shap_explanation = relationship(
        "ShapExplanation",
        back_populates="prediction",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


    retention_tracking = relationship(
        "RetentionTracking",
        back_populates="prediction",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
