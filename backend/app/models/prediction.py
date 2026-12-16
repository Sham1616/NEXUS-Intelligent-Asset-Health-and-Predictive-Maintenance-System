from datetime import datetime
from typing import Any, Dict, List
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, utc_now


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        Index("ix_predictions_asset_predicted_at", "asset_id", "predicted_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    health_score: Mapped[float] = mapped_column(Float, nullable=False)
    health_status: Mapped[str] = mapped_column(String(32), nullable=False)
    failure_probability: Mapped[float] = mapped_column(Float, nullable=False)
    failure_risk_label: Mapped[str] = mapped_column(String(32), nullable=False)
    predicted_rul_days: Mapped[float] = mapped_column(Float, nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    explanation_method: Mapped[str] = mapped_column(String(40), nullable=False)
    contributing_factors: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    recommendation_text: Mapped[str] = mapped_column(Text, nullable=False)
    recommendation_source: Mapped[str] = mapped_column(String(32), nullable=False, default="rule_based")
    data_window_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_stale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    predicted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )

    asset = relationship("Asset", back_populates="predictions")
