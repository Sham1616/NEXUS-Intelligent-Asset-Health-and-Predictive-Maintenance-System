from datetime import date, datetime
from typing import Optional
from sqlalchemy import Date, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, utc_now


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    location: Mapped[str] = mapped_column(String(150), nullable=False)
    building: Mapped[str] = mapped_column(String(120), nullable=False)
    manufacturer: Mapped[str] = mapped_column(String(120), nullable=False)
    model_number: Mapped[str] = mapped_column(String(120), nullable=False)
    serial_number: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    installation_date: Mapped[date] = mapped_column(Date, nullable=False)
    commissioning_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    last_maintenance_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    next_maintenance_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    operational_status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="Operational", index=True
    )

    # Prediction summary fields (null when insufficient sensor history exists)
    health_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True, index=True)
    failure_probability: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    predicted_rul_days: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    prediction_status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="insufficient_data"
    )
    last_sensor_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    simulation_profile: Mapped[str] = mapped_column(String(32), nullable=False, default="healthy")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    sensor_readings = relationship(
        "SensorReading", back_populates="asset", cascade="all, delete-orphan"
    )
    predictions = relationship(
        "Prediction", back_populates="asset", cascade="all, delete-orphan"
    )
    alerts = relationship(
        "Alert", back_populates="asset", cascade="all, delete-orphan"
    )
    work_orders = relationship(
        "WorkOrder", back_populates="asset", cascade="all, delete-orphan"
    )
    maintenance_records = relationship(
        "MaintenanceRecord", back_populates="asset", cascade="all, delete-orphan"
    )
