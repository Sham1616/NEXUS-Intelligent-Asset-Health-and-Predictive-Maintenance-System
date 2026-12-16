from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict


class ContributingFactor(BaseModel):
    feature: str
    sensor_type: Optional[str] = None
    impact: float
    direction: str  # "risk_increasing" | "healthy_indicator"
    description: str
    current_value: Optional[float] = None
    normal_range: Optional[str] = None


class PredictionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[int] = None
    asset_id: int
    asset_code: Optional[str] = None
    asset_name: Optional[str] = None
    asset_type: Optional[str] = None
    status: str = "ready"  # "ready" | "insufficient_data" | "stale_data"
    status_message: Optional[str] = None
    health_score: Optional[float] = None
    health_status: Optional[str] = None
    failure_probability: Optional[float] = None
    failure_risk_label: Optional[str] = None
    predicted_rul_days: Optional[float] = None
    rul_disclaimer: str = (
        "Estimated remaining useful life based on synthetic training patterns and available sensor history; not a guaranteed failure date."
    )
    model_version: Optional[str] = None
    explanation_method: Optional[str] = None
    contributing_factors: List[ContributingFactor] = []
    recommendation_text: Optional[str] = None
    recommendation_source: Optional[str] = None
    data_window_count: int = 0
    is_stale: bool = False
    last_sensor_at: Optional[datetime] = None
    predicted_at: Optional[datetime] = None
