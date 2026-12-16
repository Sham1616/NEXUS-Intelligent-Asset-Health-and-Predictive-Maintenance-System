from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, utc_now


class SensorConfiguration(Base):
    __tablename__ = "sensor_configurations"
    __table_args__ = (
        UniqueConstraint("asset_type", "sensor_type", name="uq_sensor_config_asset_sensor"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    sensor_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    min_valid: Mapped[float] = mapped_column(Float, nullable=False)
    max_valid: Mapped[float] = mapped_column(Float, nullable=False)
    normal_min: Mapped[float] = mapped_column(Float, nullable=False)
    normal_max: Mapped[float] = mapped_column(Float, nullable=False)
    warning_max: Mapped[float] = mapped_column(Float, nullable=False)
    critical_max: Mapped[float] = mapped_column(Float, nullable=False)
    stale_threshold_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (
        UniqueConstraint("asset_id", "sensor_type", "timestamp", name="uq_sensor_reading_dedup"),
        Index("ix_sensor_readings_asset_type_ts", "asset_id", "sensor_type", "timestamp"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sensor_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    data_source: Mapped[str] = mapped_column(String(40), nullable=False, default="api")
    is_anomaly: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_late: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    asset = relationship("Asset", back_populates="sensor_readings")


class RejectedSensorReading(Base):
    __tablename__ = "rejected_sensor_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("assets.id", ondelete="SET NULL"), nullable=True, index=True
    )
    asset_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    sensor_type: Mapped[str] = mapped_column(String(50), nullable=False)
    raw_value: Mapped[str] = mapped_column(String(100), nullable=False)
    unit: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    data_source: Mapped[str] = mapped_column(String(40), nullable=False, default="api")
    rejection_reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
