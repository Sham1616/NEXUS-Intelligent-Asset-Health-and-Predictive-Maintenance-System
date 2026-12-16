from typing import List, Optional, Tuple
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.asset import Asset
from app.models.work_order import MaintenanceRecord, WorkOrder
from app.schemas.asset import AssetCreate, AssetUpdate
from app.services.audit_service import record_audit_log


def list_assets(
    db: Session,
    search: Optional[str] = None,
    asset_type: Optional[str] = None,
    health_status: Optional[str] = None,
    operational_status: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> Tuple[List[Asset], int]:
    query = db.query(Asset)

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Asset.asset_code.ilike(term),
                Asset.name.ilike(term),
                Asset.location.ilike(term),
                Asset.building.ilike(term),
                Asset.manufacturer.ilike(term),
            )
        )
    if asset_type:
        query = query.filter(Asset.asset_type == asset_type)
    if operational_status:
        query = query.filter(Asset.operational_status == operational_status)
    if health_status:
        hs = health_status.lower()
        if hs == "good":
            query = query.filter(Asset.health_score >= 80.0)
        elif hs == "watch":
            query = query.filter(Asset.health_score >= 50.0, Asset.health_score < 80.0)
        elif hs == "critical":
            query = query.filter(Asset.health_score < 50.0)
        elif hs == "insufficient_data":
            query = query.filter(Asset.health_score.is_(None))

    total = query.count()
    items = (
        query.order_by(Asset.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def get_asset_or_404(db: Session, asset_id: int) -> Asset:
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise NotFoundError(f"Asset with ID {asset_id} not found.")
    return asset


def create_asset(db: Session, payload: AssetCreate, user_id: Optional[int] = None) -> Asset:
    code_upper = payload.asset_code.strip().upper()
    if db.query(Asset).filter(Asset.asset_code == code_upper).first():
        raise ConflictError(f"Asset code '{code_upper}' already exists.")
    if db.query(Asset).filter(Asset.serial_number == payload.serial_number.strip()).first():
        raise ConflictError(f"Serial number '{payload.serial_number}' already exists.")

    asset = Asset(
        asset_code=code_upper,
        name=payload.name.strip(),
        asset_type=payload.asset_type,
        description=payload.description,
        location=payload.location.strip(),
        building=payload.building.strip(),
        manufacturer=payload.manufacturer.strip(),
        model_number=payload.model_number.strip(),
        serial_number=payload.serial_number.strip(),
        installation_date=payload.installation_date,
        last_maintenance_date=payload.last_maintenance_date,
        operational_status=payload.operational_status,
        simulation_profile=payload.simulation_profile,
        health_score=None,
        failure_probability=None,
        predicted_rul_days=None,
        prediction_status="insufficient_data",
    )
    db.add(asset)
    db.flush()
    record_audit_log(
        db,
        "ASSET_CREATED",
        "asset",
        str(asset.id),
        user_id,
        {"asset_code": asset.asset_code, "asset_type": asset.asset_type},
    )
    db.commit()
    db.refresh(asset)
    return asset


def update_asset(
    db: Session, asset_id: int, payload: AssetUpdate, user_id: Optional[int] = None
) -> Asset:
    asset = get_asset_or_404(db, asset_id)
    data = payload.model_dump(exclude_unset=True)

    if "serial_number" in data and data["serial_number"]:
        existing = (
            db.query(Asset)
            .filter(Asset.serial_number == data["serial_number"].strip(), Asset.id != asset.id)
            .first()
        )
        if existing:
            raise ConflictError(f"Serial number '{data['serial_number']}' is already registered.")
        data["serial_number"] = data["serial_number"].strip()

    for key, val in data.items():
        setattr(asset, key, val)

    record_audit_log(
        db,
        "ASSET_UPDATED",
        "asset",
        str(asset.id),
        user_id,
        {"updated_fields": list(data.keys())},
    )
    db.commit()
    db.refresh(asset)
    return asset


def delete_asset(db: Session, asset_id: int, user_id: Optional[int] = None) -> None:
    asset = get_asset_or_404(db, asset_id)
    active_wo = (
        db.query(WorkOrder)
        .filter(
            WorkOrder.asset_id == asset_id,
            WorkOrder.status.in_(["Open", "Assigned", "In Progress", "Waiting for Parts"]),
        )
        .first()
    )
    if active_wo:
        raise ConflictError(
            f"Cannot delete asset {asset.asset_code} while active work order "
            f"{active_wo.work_order_number} ({active_wo.status}) exists. Set status to Offline instead."
        )
    code = asset.asset_code
    db.delete(asset)
    record_audit_log(
        db,
        "ASSET_DELETED",
        "asset",
        str(asset_id),
        user_id,
        {"asset_code": code},
    )
    db.commit()


def get_asset_maintenance_history(db: Session, asset_id: int) -> List[MaintenanceRecord]:
    get_asset_or_404(db, asset_id)
    return (
        db.query(MaintenanceRecord)
        .filter(MaintenanceRecord.asset_id == asset_id)
        .order_by(MaintenanceRecord.performed_at.desc())
        .all()
    )
