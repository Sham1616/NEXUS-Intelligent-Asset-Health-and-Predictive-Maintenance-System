from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models.user import User
from app.models.work_order import WorkOrder
from app.schemas.asset import AssetCreate, AssetListResponse, AssetResponse, AssetUpdate
from app.schemas.operations import MaintenanceRecordResponse
from app.services.asset_service import (
    create_asset,
    delete_asset,
    get_asset_maintenance_history,
    get_asset_or_404,
    list_assets,
    update_asset,
)

router = APIRouter(prefix="/assets", tags=["Assets"])


@router.get("", response_model=AssetListResponse)
def get_assets(
    search: Optional[str] = Query(default=None),
    asset_type: Optional[str] = Query(default=None),
    health_status: Optional[str] = Query(default=None),
    operational_status: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AssetListResponse:
    items, total = list_assets(
        db,
        search=search,
        asset_type=asset_type,
        health_status=health_status,
        operational_status=operational_status,
        page=page,
        page_size=page_size,
    )
    # Technicians see assets overall or assigned; keep full read for assigned work context
    return AssetListResponse(
        items=[AssetResponse.model_validate(a) for a in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=AssetResponse, status_code=status.HTTP_201_CREATED)
def post_asset(
    payload: AssetCreate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> AssetResponse:
    asset = create_asset(db, payload, current_user.id)
    return AssetResponse.model_validate(asset)


@router.get("/{asset_id}", response_model=AssetResponse)
def get_asset(
    asset_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AssetResponse:
    asset = get_asset_or_404(db, asset_id)
    if current_user.role == "technician":
        assigned = (
            db.query(WorkOrder)
            .filter(
                WorkOrder.asset_id == asset_id,
                WorkOrder.assigned_technician_id == current_user.id,
            )
            .first()
        )
        if not assigned:
            from app.core.exceptions import ForbiddenError
            raise ForbiddenError("Technicians can only view details of assets assigned to their work orders.")
    return AssetResponse.model_validate(asset)


@router.put("/{asset_id}", response_model=AssetResponse)
def put_asset(
    asset_id: int,
    payload: AssetUpdate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> AssetResponse:
    asset = update_asset(db, asset_id, payload, current_user.id)
    return AssetResponse.model_validate(asset)


@router.delete("/{asset_id}", status_code=status.HTTP_200_OK)
def remove_asset(
    asset_id: int,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict:
    delete_asset(db, asset_id, current_user.id)
    return {"message": f"Asset {asset_id} deleted successfully."}


@router.get("/{asset_id}/maintenance-history", response_model=List[MaintenanceRecordResponse])
def get_maintenance_history(
    asset_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[MaintenanceRecordResponse]:
    records = get_asset_maintenance_history(db, asset_id)
    res: List[MaintenanceRecordResponse] = []
    for r in records:
        item = MaintenanceRecordResponse.model_validate(r)
        if r.asset:
            item.asset_code = r.asset.asset_code
            item.asset_name = r.asset.name
        if r.performed_by:
            item.performed_by_name = r.performed_by.full_name
        res.append(item)
    return res
