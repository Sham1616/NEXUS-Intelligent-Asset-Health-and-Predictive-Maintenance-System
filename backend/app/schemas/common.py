from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field

UserRole = Literal["admin", "maintenance_manager", "technician"]
AssetType = Literal["Pump", "Chiller", "Generator", "AHU", "Elevator"]
OperationalStatus = Literal["Operational", "Maintenance", "Degraded", "Critical", "Offline"]
SimulationProfile = Literal[
    "healthy",
    "degrading",
    "critical",
    "abnormal_temperature",
    "excessive_vibration",
    "pressure_anomaly",
    "excessive_power",
    "intermittent_failure",
    "stale_delayed",
]
SensorType = Literal["temperature", "vibration", "pressure", "power_consumption", "runtime_hours"]
AlertSeverity = Literal["Low", "Medium", "High", "Critical"]
AlertStatus = Literal["Open", "Acknowledged", "Resolved"]
WorkOrderPriority = Literal["Low", "Medium", "High", "Critical"]
WorkOrderStatus = Literal[
    "Open",
    "Assigned",
    "In Progress",
    "Waiting for Parts",
    "Completed",
    "Cancelled",
]
