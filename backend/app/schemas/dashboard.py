from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class DashboardSummaryResponse(BaseModel):
    total_assets: int
    healthy_assets: int
    watch_assets: int
    critical_assets: int
    insufficient_data_assets: int
    active_alerts: int
    critical_alerts: int
    open_work_orders: int
    in_progress_work_orders: int
    completed_work_orders_30d: int
    average_health_score: Optional[float] = None


class HealthDistributionBucket(BaseModel):
    label: str
    count: int
    color: str


class HealthTrendPoint(BaseModel):
    timestamp: str
    avg_health_score: float
    avg_failure_probability: float
    predictions_count: int


class FailureRiskBucket(BaseModel):
    risk_level: str
    count: int


class MaintenanceActivityPoint(BaseModel):
    period: str
    work_orders_completed: int
    alerts_resolved: int


class SimulatorStatusResponse(BaseModel):
    running: bool
    interval_seconds: int
    cycles_completed: int
    last_run_at: Optional[datetime] = None
    last_readings_generated: int = 0
    active_assets_count: int = 0
    last_error: Optional[str] = None
    consecutive_errors: int = 0


class SimulatorStartRequest(BaseModel):
    interval_seconds: int = 15
    asset_ids: Optional[List[int]] = None
