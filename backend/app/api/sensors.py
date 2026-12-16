from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.exceptions import ForbiddenError
from app.database.session import get_db
from app.models.user import User
from app.models.work_order import WorkOrder
from app.schemas.sensor import (
    AssetSensorSummaryResponse,
    BulkIngestResult,
    BulkSensorIngestRequest,
    RejectedReadingResponse,
    SensorConfigResponse,
    SensorConfigUpdate,
    SensorReadingCreate,
    SensorReadingResponse,
)
from app.services.sensor_service import (
    get_asset_sensor_summary,
    get_rejected_readings,
    get_sensor_history,
    ingest_bulk_readings,
    ingest_csv,
    ingest_single_reading,
    list_all_sensor_configs,
    update_sensor_config,
)

router = APIRouter(prefix="/sensors", tags=["Sensors"])


@router.get("/configs", response_model=List[SensorConfigResponse])
def get_sensor_configs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[SensorConfigResponse]:
    configs = list_all_sensor_configs(db)
    return [SensorConfigResponse.model_validate(c) for c in configs]


@router.put("/configs/{config_id}", response_model=SensorConfigResponse)
def put_sensor_config(
    config_id: int,
    payload: SensorConfigUpdate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> SensorConfigResponse:
    cfg = update_sensor_config(db, config_id, payload, current_user.id)
    return SensorConfigResponse.model_validate(cfg)


@router.get("/rejected", response_model=List[RejectedReadingResponse])
def get_rejected_sensor_readings(
    asset_id: Optional[int] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> List[RejectedReadingResponse]:
    rows = get_rejected_readings(db, asset_id=asset_id, limit=limit)
    return [RejectedReadingResponse.model_validate(r) for r in rows]


@router.post("/ingest", response_model=SensorReadingResponse, status_code=status.HTTP_201_CREATED)
def ingest_reading(
    payload: SensorReadingCreate,
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> SensorReadingResponse:
    reading = ingest_single_reading(db, payload, run_prediction=True)
    return SensorReadingResponse.model_validate(reading)


@router.post("/bulk", response_model=BulkIngestResult, status_code=status.HTTP_200_OK)
def ingest_bulk(
    payload: BulkSensorIngestRequest,
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> BulkIngestResult:
    return ingest_bulk_readings(db, payload.readings, run_prediction=payload.run_prediction)


@router.post("/upload-csv", response_model=BulkIngestResult, status_code=status.HTTP_200_OK)
async def upload_csv(
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> BulkIngestResult:
    content = await file.read()
    return ingest_csv(db, content, file.filename or "upload.csv")


@router.get("/{asset_id}", response_model=AssetSensorSummaryResponse)
def get_asset_sensors(
    asset_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AssetSensorSummaryResponse:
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
            raise ForbiddenError("Technicians can only view sensors for assets in their assigned work orders.")
    return get_asset_sensor_summary(db, asset_id)


@router.get("/{asset_id}/history", response_model=List[SensorReadingResponse])
def get_asset_sensor_history(
    asset_id: int,
    sensor_type: Optional[str] = Query(default=None),
    start_time: Optional[datetime] = Query(default=None),
    end_time: Optional[datetime] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[SensorReadingResponse]:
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
            raise ForbiddenError("Technicians can only view sensor history for assigned work orders.")
    rows = get_sensor_history(
        db,
        asset_id=asset_id,
        sensor_type=sensor_type,
        start_time=start_time,
        end_time=end_time,
        limit=limit,
    )
    return [SensorReadingResponse.model_validate(r) for r in rows]
