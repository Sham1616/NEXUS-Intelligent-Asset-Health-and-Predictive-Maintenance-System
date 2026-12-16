from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import AssetType, OperationalStatus, SimulationProfile


class AssetCreate(BaseModel):
    asset_code: str = Field(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(..., min_length=2, max_length=150)
    asset_type: AssetType
    description: Optional[str] = Field(default=None, max_length=1000)
    location: str = Field(..., min_length=2, max_length=150)
    building: str = Field(..., min_length=1, max_length=120)
    manufacturer: str = Field(..., min_length=2, max_length=120)
    model_number: str = Field(..., min_length=1, max_length=120)
    serial_number: str = Field(..., min_length=2, max_length=120)
    installation_date: date
    commissioning_date: Optional[date] = None
    last_maintenance_date: Optional[date] = None
    next_maintenance_date: Optional[date] = None
    operational_status: OperationalStatus = "Operational"
    simulation_profile: SimulationProfile = "healthy"


class AssetUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    asset_type: Optional[AssetType] = None
    description: Optional[str] = Field(default=None, max_length=1000)
    location: Optional[str] = Field(default=None, min_length=2, max_length=150)
    building: Optional[str] = Field(default=None, min_length=1, max_length=120)
    manufacturer: Optional[str] = Field(default=None, min_length=2, max_length=120)
    model_number: Optional[str] = Field(default=None, min_length=1, max_length=120)
    serial_number: Optional[str] = Field(default=None, min_length=2, max_length=120)
    installation_date: Optional[date] = None
    commissioning_date: Optional[date] = None
    last_maintenance_date: Optional[date] = None
    next_maintenance_date: Optional[date] = None
    operational_status: Optional[OperationalStatus] = None
    simulation_profile: Optional[SimulationProfile] = None


class AssetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_code: str
    name: str
    asset_type: str
    description: Optional[str] = None
    location: str
    building: str
    manufacturer: str
    model_number: str
    serial_number: str
    installation_date: date
    commissioning_date: Optional[date] = None
    last_maintenance_date: Optional[date] = None
    next_maintenance_date: Optional[date] = None
    operational_status: str
    health_score: Optional[float] = None
    failure_probability: Optional[float] = None
    predicted_rul_days: Optional[float] = None
    prediction_status: str
    last_sensor_at: Optional[datetime] = None
    simulation_profile: str
    created_at: datetime
    updated_at: datetime


class AssetListResponse(BaseModel):
    items: List[AssetResponse]
    total: int
    page: int
    page_size: int
