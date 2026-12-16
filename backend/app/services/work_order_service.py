from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.models.alert import Alert
from app.models.asset import Asset
from app.models.user import User
from app.models.work_order import MaintenanceRecord, WorkOrder
from app.schemas.operations import (
    WorkOrderAssignRequest,
    WorkOrderCompleteRequest,
    WorkOrderCreate,
    WorkOrderUpdate,
)
from app.services.alert_service import _generate_work_order_number
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_notification_for_user, create_notifications_for_roles


def list_work_orders(
    db: Session,
    current_user: User,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    asset_id: Optional[int] = None,
    assigned_to_me: bool = False,
) -> List[WorkOrder]:
    query = db.query(WorkOrder)

    # Technicians only see their assigned work orders
    if current_user.role == "technician" or assigned_to_me:
        query = query.filter(WorkOrder.assigned_technician_id == current_user.id)

    if status:
        query = query.filter(WorkOrder.status == status)
    if priority:
        query = query.filter(WorkOrder.priority == priority)
    if asset_id:
        query = query.filter(WorkOrder.asset_id == asset_id)

    return query.order_by(WorkOrder.created_at.desc()).all()


def get_work_order_or_404(db: Session, work_order_id: int) -> WorkOrder:
    wo = db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first()
    if not wo:
        raise NotFoundError(f"Work order {work_order_id} not found.")
    return wo


def _check_work_order_access(wo: WorkOrder, current_user: User) -> None:
    if current_user.role == "technician" and wo.assigned_technician_id != current_user.id:
        raise ForbiddenError("Technicians can only access or modify work orders assigned to them.")


def create_work_order(db: Session, payload: WorkOrderCreate, creator: User) -> WorkOrder:
    asset = db.query(Asset).filter(Asset.id == payload.asset_id).first()
    if not asset:
        raise NotFoundError(f"Asset {payload.asset_id} not found.")

    if payload.alert_id is not None:
        alert = db.query(Alert).filter(Alert.id == payload.alert_id).first()
        if not alert:
            raise NotFoundError(f"Alert {payload.alert_id} not found.")
        existing_wo = (
            db.query(WorkOrder)
            .filter(
                WorkOrder.alert_id == payload.alert_id,
                WorkOrder.status.in_(["Open", "Assigned", "In Progress"]),
            )
            .first()
        )
        if existing_wo:
            raise ConflictError(
                f"Active work order {existing_wo.work_order_number} already exists for alert {payload.alert_id}."
            )

    status = "Open"
    if payload.assigned_technician_id is not None:
        tech = db.query(User).filter(User.id == payload.assigned_technician_id).first()
        if not tech or tech.role != "technician":
            raise ValidationError("Assigned user must be an active technician.")
        status = "Assigned"

    wo = WorkOrder(
        work_order_number=_generate_work_order_number(db),
        asset_id=asset.id,
        alert_id=payload.alert_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        priority=payload.priority,
        assigned_technician_id=payload.assigned_technician_id,
        created_by_id=creator.id,
        status=status,
        due_date=payload.due_date,
        maintenance_notes=payload.maintenance_notes,
    )
    db.add(wo)
    db.flush()
    record_audit_log(
        db,
        "WORK_ORDER_CREATED",
        "work_order",
        str(wo.id),
        creator.id,
        {"work_order_number": wo.work_order_number, "asset_id": asset.id},
    )
    db.commit()
    db.refresh(wo)
    return wo


def update_work_order(
    db: Session, work_order_id: int, payload: WorkOrderUpdate, current_user: User
) -> WorkOrder:
    wo = get_work_order_or_404(db, work_order_id)
    _check_work_order_access(wo, current_user)

    if payload.version is not None and payload.version != wo.version:
        raise ConflictError(
            "Work order was modified concurrently by another user. Refresh and retry."
        )

    if wo.status == "Completed":
        raise ValidationError("Completed work orders cannot be modified.")

    data = payload.model_dump(exclude_unset=True, exclude={"version"})

    if current_user.role == "technician":
        # Technicians can update status (to In Progress / Waiting for Parts) and maintenance_notes only
        disallowed = set(data.keys()) - {"status", "maintenance_notes"}
        if disallowed:
            raise ForbiddenError("Technicians may only update status and maintenance notes.")
        if "status" in data and data["status"] not in ("In Progress", "Waiting for Parts", "Assigned"):
            raise ValidationError("Use the completion endpoint to mark a work order as Completed.")

    if "assigned_technician_id" in data and data["assigned_technician_id"] is not None:
        tech = db.query(User).filter(User.id == data["assigned_technician_id"]).first()
        if not tech or tech.role != "technician":
            raise ValidationError("Assigned user must be a technician.")
        if wo.status == "Open" and "status" not in data:
            wo.status = "Assigned"

    for key, val in data.items():
        setattr(wo, key, val)

    wo.version += 1
    record_audit_log(
        db,
        "WORK_ORDER_UPDATED",
        "work_order",
        str(wo.id),
        current_user.id,
        {"updated_fields": list(data.keys()), "status": wo.status},
    )
    db.commit()
    db.refresh(wo)
    return wo


def assign_work_order(
    db: Session, work_order_id: int, payload: WorkOrderAssignRequest, current_user: User
) -> WorkOrder:
    wo = get_work_order_or_404(db, work_order_id)
    if wo.status == "Completed":
        raise ValidationError("Cannot reassign a completed work order.")

    tech = db.query(User).filter(User.id == payload.technician_id).first()
    if not tech or tech.role != "technician" or not tech.is_active:
        raise ValidationError("Target user must be an active technician.")

    wo.assigned_technician_id = tech.id
    if wo.status == "Open":
        wo.status = "Assigned"
    if payload.due_date is not None:
        wo.due_date = payload.due_date
    if payload.notes:
        wo.maintenance_notes = payload.notes
    wo.version += 1

    record_audit_log(
        db,
        "WORK_ORDER_ASSIGNED",
        "work_order",
        str(wo.id),
        current_user.id,
        {"technician_id": tech.id, "technician_name": tech.full_name},
    )
    create_notification_for_user(
        db,
        user_id=tech.id,
        notification_type="work_order_assigned",
        title=f"Assigned {wo.work_order_number}",
        message=f"You have been assigned: {wo.title}",
        entity_type="work_order",
        entity_id=wo.id,
        dedup_key=f"wo_assign:{wo.id}:{tech.id}",
    )
    db.commit()
    db.refresh(wo)
    return wo


def complete_work_order(
    db: Session, work_order_id: int, payload: WorkOrderCompleteRequest, current_user: User
) -> WorkOrder:
    wo = get_work_order_or_404(db, work_order_id)
    _check_work_order_access(wo, current_user)

    if payload.version is not None and payload.version != wo.version:
        raise ConflictError(
            "Work order was updated concurrently. Please reload before completing."
        )

    if wo.status == "Completed":
        raise ConflictError("Work order is already completed.")

    now = datetime.now(timezone.utc)
    wo.status = "Completed"
    wo.completion_report = payload.completion_report.strip()
    if payload.maintenance_notes:
        wo.maintenance_notes = payload.maintenance_notes.strip()
    wo.completed_at = now
    wo.version += 1

    # Record maintenance history
    maint = MaintenanceRecord(
        asset_id=wo.asset_id,
        work_order_id=wo.id,
        performed_by_id=current_user.id,
        maintenance_type=payload.maintenance_type,
        summary=payload.completion_report.strip(),
        parts_replaced=payload.parts_replaced,
        downtime_hours=payload.downtime_hours,
        performed_at=now,
    )
    db.add(maint)

    asset = db.query(Asset).filter(Asset.id == wo.asset_id).first()
    if asset:
        asset.last_maintenance_date = now.date()
        if asset.operational_status == "Maintenance":
            asset.operational_status = "Operational"

    if payload.resolve_related_alert and wo.alert_id is not None:
        alert = db.query(Alert).filter(Alert.id == wo.alert_id).first()
        if alert and alert.status != "Resolved":
            alert.status = "Resolved"
            alert.resolved_by_id = current_user.id
            alert.resolved_at = now

    record_audit_log(
        db,
        "WORK_ORDER_COMPLETED",
        "work_order",
        str(wo.id),
        current_user.id,
        {
            "work_order_number": wo.work_order_number,
            "asset_id": wo.asset_id,
            "resolved_alert_id": wo.alert_id if payload.resolve_related_alert else None,
        },
    )
    create_notifications_for_roles(
        db,
        roles=["admin", "maintenance_manager"],
        notification_type="work_order_completed",
        title=f"Completed {wo.work_order_number}",
        message=f"{current_user.full_name} completed work order on asset #{wo.asset_id}.",
        entity_type="work_order",
        entity_id=wo.id,
        dedup_key=f"wo_completed:{wo.id}",
    )
    db.commit()
    db.refresh(wo)
    return wo
