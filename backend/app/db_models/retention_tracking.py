import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import mapped_column, relationship

from backend.app.db_models.base import Base


class RetentionTracking(Base):
    __tablename__ = "retention_tracking"

    __table_args__ = (
        CheckConstraint(
            "retention_status IN ('pending', 'contacted', 'retained', 'lost')",
            name="ck_retention_tracking_status",
        ),
        CheckConstraint(
            "monthly_charges >= 0",
            name="ck_retention_tracking_monthly_charges",
        ),
        CheckConstraint(
            "monthly_revenue_saved >= 0",
            name="ck_retention_tracking_monthly_revenue_saved",
        ),
        CheckConstraint(
            "annual_revenue_saved >= 0",
            name="ck_retention_tracking_annual_revenue_saved",
        ),
    )

    prediction_id = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("model_predictions.id", ondelete="CASCADE"),
        primary_key=True,
    )

    retention_status = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default="pending",
    )

    monthly_charges = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    monthly_revenue_saved = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=0,
        server_default="0",
    )

    annual_revenue_saved = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=0,
        server_default="0",
    )

    updated_at = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    prediction = relationship(
        "ModelPrediction",
        back_populates="retention_tracking",
    )
