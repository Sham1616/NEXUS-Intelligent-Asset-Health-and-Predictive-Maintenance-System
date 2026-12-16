from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator
import math

from app.schemas.common import AssetType, SensorType


class SensorReadingCreate(BaseModel):
    asset_id: Optional[int] = None
    asset_code: Optional[str] = None
    sensor_type: SensorType
    value: float
    unit: Optional[str] = Field(default=None, max_length=24)
    timestamp: Optional[datetime] = None
    data_source: str = Field(default="api", max_length=40)

    @field_validator("value")
    @classmethod
    def check_finite_value(cls, v: float) -> float:
        if math.isnan(v) or math.isinf(v):
            raise ValueError("Sensor value must be a finite number")
        return v


class BulkSensorIngestRequest(BaseModel):
    readings: List[SensorReadingCreate] = Field(..., min_length=1, max_length=1000)
    run_prediction: bool = True


class SensorReadingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_id: int
    sensor_type: str
    value: float
    unit: str
    timestamp: datetime
    data_source: str
    is_anomaly: bool
    is_late: bool
    created_at: datetime


class RejectedReadingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_id: Optional[int] = None
    asset_code: Optional[str] = None
    sensor_type: str
    raw_value: str
    unit: Optional[str] = None
    timestamp: Optional[datetime] = None
    data_source: str
    rejection_reason: str
    created_at: datetime


class BulkIngestResult(BaseModel):
    accepted_count: int
    rejected_count: int
    duplicate_count: int
    late_count: int
    accepted: List[SensorReadingResponse]
    errors: List[Dict[str, Any]]
    predictions_triggered: int = 0


class SensorConfigResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_type: str
    sensor_type: str
    unit: str
    min_valid: float
    max_valid: float
    normal_min: float
    normal_max: float
    warning_max: float
    critical_max: float
    stale_threshold_minutes: int
    updated_at: datetime


class SensorConfigUpdate(BaseModel):
    min_valid: Optional[float] = None
    max_valid: Optional[float] = None
    normal_min: Optional[float] = None
    normal_max: Optional[float] = None
    warning_max: Optional[float] = None
    critical_max: Optional[float] = None
    stale_threshold_minutes: Optional[int] = Field(default=None, ge=5, le=1440)


class AssetSensorSummaryResponse(BaseModel):
    asset_id: int
    asset_code: str
    asset_type: str
    last_sensor_at: Optional[datetime] = None
    is_stale: bool
    stale_reason: Optional[str] = None
    latest_readings: Dict[str, SensorReadingResponse]
    missing_core_sensors: List[str]
    rejected_recent_count: int
