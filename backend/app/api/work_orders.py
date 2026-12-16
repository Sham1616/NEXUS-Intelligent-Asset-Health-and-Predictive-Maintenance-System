from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models.user import User
from app.models.work_order import MaintenanceRecord
from app.schemas.operations import (
    MaintenanceRecordResponse,
    WorkOrderAssignRequest,
    WorkOrderCompleteRequest,
    WorkOrderCreate,
    WorkOrderResponse,
    WorkOrderUpdate,
)
from app.services.work_order_service import (
    assign_work_order,
    complete_work_order,
    create_work_order,
    get_work_order_or_404,
    list_work_orders,
    update_work_order,
)

router = APIRouter(prefix="/work-orders", tags=["Work Orders"])


def _serialize_wo(wo) -> WorkOrderResponse:
    resp = WorkOrderResponse.model_validate(wo)
    if wo.asset:
        resp.asset_code = wo.asset.asset_code
        resp.asset_name = wo.asset.name
        resp.asset_type = wo.asset.asset_type
    if wo.assigned_technician:
        resp.assigned_technician_name = wo.assigned_technician.full_name
    return resp


@router.get("", response_model=List[WorkOrderResponse])
def get_work_orders(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    asset_id: Optional[int] = Query(default=None),
    assigned_to_me: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[WorkOrderResponse]:
    rows = list_work_orders(
        db,
        current_user=current_user,
        status=status_filter,
        priority=priority,
        asset_id=asset_id,
        assigned_to_me=assigned_to_me,
    )
    return [_serialize_wo(w) for w in rows]


@router.get("/maintenance-history", response_model=List[MaintenanceRecordResponse])
def list_all_maintenance_records(
    asset_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[MaintenanceRecordResponse]:
    query = db.query(MaintenanceRecord)
    if current_user.role == "technician":
        query = query.filter(MaintenanceRecord.performed_by_id == current_user.id)
    if asset_id:
        query = query.filter(MaintenanceRecord.asset_id == asset_id)
    rows = query.order_by(MaintenanceRecord.performed_at.desc()).limit(100).all()
    out: List[MaintenanceRecordResponse] = []
    for r in rows:
        item = MaintenanceRecordResponse.model_validate(r)
        if r.asset:
            item.asset_code = r.asset.asset_code
            item.asset_name = r.asset.name
        if r.performed_by:
            item.performed_by_name = r.performed_by.full_name
        out.append(item)
    return out


@router.get("/{work_order_id}", response_model=WorkOrderResponse)
def get_work_order(
    work_order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkOrderResponse:
    wo = get_work_order_or_404(db, work_order_id)
    if current_user.role == "technician" and wo.assigned_technician_id != current_user.id:
        from app.core.exceptions import ForbiddenError
        raise ForbiddenError("Technicians can only view work orders assigned to them.")
    return _serialize_wo(wo)


@router.post("", response_model=WorkOrderResponse, status_code=status.HTTP_201_CREATED)
def post_work_order(
    payload: WorkOrderCreate,
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> WorkOrderResponse:
    wo = create_work_order(db, payload, current_user)
    return _serialize_wo(wo)


@router.put("/{work_order_id}", response_model=WorkOrderResponse)
def put_work_order(
    work_order_id: int,
    payload: WorkOrderUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkOrderResponse:
    wo = update_work_order(db, work_order_id, payload, current_user)
    return _serialize_wo(wo)


@router.post("/{work_order_id}/assign", response_model=WorkOrderResponse)
def post_assign_work_order(
    work_order_id: int,
    payload: WorkOrderAssignRequest,
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> WorkOrderResponse:
    wo = assign_work_order(db, work_order_id, payload, current_user)
    return _serialize_wo(wo)


@router.post("/{work_order_id}/complete", response_model=WorkOrderResponse)
def post_complete_work_order(
    work_order_id: int,
    payload: WorkOrderCompleteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkOrderResponse:
    wo = complete_work_order(db, work_order_id, payload, current_user)
    return _serialize_wo(wo)
