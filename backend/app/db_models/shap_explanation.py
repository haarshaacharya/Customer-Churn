import uuid

from sqlalchemy import DateTime, Float, ForeignKey, Text, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import mapped_column, relationship

from backend.app.db_models.base import Base


class ShapExplanation(Base):
    __tablename__ = "shap_explanations"

    id = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )

    prediction_id = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("model_predictions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    base_value = mapped_column(
        Float,
        nullable=False,
    )

    feature_importance = mapped_column(
        JSONB,
        nullable=False,
    )

    explanation_text = mapped_column(
        Text,
        nullable=True,
    )

    created_at = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    prediction = relationship(
        "ModelPrediction",
        back_populates="shap_explanation",
    )
