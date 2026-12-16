from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import WorkOrderPriority, WorkOrderStatus


class AlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_id: int
    asset_code: Optional[str] = None
    asset_name: Optional[str] = None
    alert_type: str
    issue_key: str
    severity: str
    title: str
    description: str
    triggering_sensor: Optional[Dict[str, Any]] = None
    occurrence_count: int
    status: str
    assigned_to_id: Optional[int] = None
    acknowledged_by_id: Optional[int] = None
    acknowledged_at: Optional[datetime] = None
    resolved_by_id: Optional[int] = None
    resolved_at: Optional[datetime] = None
    last_triggered_at: datetime
    created_at: datetime


class WorkOrderCreate(BaseModel):
    asset_id: int
    alert_id: Optional[int] = None
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=5, max_length=2000)
    priority: WorkOrderPriority = "Medium"
    assigned_technician_id: Optional[int] = None
    due_date: Optional[datetime] = None
    maintenance_notes: Optional[str] = Field(default=None, max_length=2000)


class WorkOrderUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=200)
    description: Optional[str] = Field(default=None, min_length=5, max_length=2000)
    priority: Optional[WorkOrderPriority] = None
    status: Optional[WorkOrderStatus] = None
    assigned_technician_id: Optional[int] = None
    due_date: Optional[datetime] = None
    maintenance_notes: Optional[str] = Field(default=None, max_length=2000)
    version: Optional[int] = None


class WorkOrderAssignRequest(BaseModel):
    technician_id: int
    due_date: Optional[datetime] = None
    notes: Optional[str] = Field(default=None, max_length=1000)


class WorkOrderCompleteRequest(BaseModel):
    completion_report: str = Field(..., min_length=10, max_length=4000)
    maintenance_notes: Optional[str] = Field(default=None, max_length=2000)
    parts_replaced: Optional[str] = Field(default=None, max_length=500)
    downtime_hours: float = Field(default=1.0, ge=0.0, le=720.0)
    maintenance_type: str = Field(default="Corrective", max_length=40)
    resolve_related_alert: bool = True
    version: Optional[int] = None


class WorkOrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    work_order_number: str
    asset_id: int
    asset_code: Optional[str] = None
    asset_name: Optional[str] = None
    asset_type: Optional[str] = None
    alert_id: Optional[int] = None
    title: str
    description: str
    priority: str
    assigned_technician_id: Optional[int] = None
    assigned_technician_name: Optional[str] = None
    created_by_id: Optional[int] = None
    status: str
    due_date: Optional[datetime] = None
    maintenance_notes: Optional[str] = None
    completion_report: Optional[str] = None
    completed_at: Optional[datetime] = None
    version: int
    created_at: datetime
    updated_at: datetime


class MaintenanceRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_id: int
    asset_code: Optional[str] = None
    asset_name: Optional[str] = None
    work_order_id: Optional[int] = None
    performed_by_id: Optional[int] = None
    performed_by_name: Optional[str] = None
    maintenance_type: str
    summary: str
    parts_replaced: Optional[str] = None
    downtime_hours: float
    performed_at: datetime
    created_at: datetime
