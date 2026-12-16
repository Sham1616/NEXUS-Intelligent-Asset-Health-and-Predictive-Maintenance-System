from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.alert import Alert
from app.models.asset import Asset
from app.models.user import User
from app.models.work_order import WorkOrder
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_notifications_for_roles

SEVERITY_RANK = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}


def _generate_work_order_number(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    count = db.query(WorkOrder).count() + 1
    while True:
        candidate = f"WO-{year}-{count:04d}"
        if not db.query(WorkOrder).filter(WorkOrder.work_order_number == candidate).first():
            return candidate
        count += 1


def _ensure_auto_work_order(db: Session, alert: Alert, asset: Asset, recommendation_text: Optional[str]) -> Optional[WorkOrder]:
    """
    Automatically create a work order for Critical alerts (or High alerts with severe risk),
    preventing duplicate open work orders for the same unresolved alert.
    """
    existing_wo = (
        db.query(WorkOrder)
        .filter(
            WorkOrder.alert_id == alert.id,
            WorkOrder.status.in_(["Open", "Assigned", "In Progress"]),
        )
        .first()
    )
    if existing_wo:
        return existing_wo

    due_hours = 12 if alert.severity == "Critical" else 48
    wo = WorkOrder(
        work_order_number=_generate_work_order_number(db),
        asset_id=asset.id,
        alert_id=alert.id,
        title=f"[{alert.severity}] {alert.title}",
        description=recommendation_text or alert.description,
        priority=alert.severity if alert.severity in ("High", "Critical") else "Medium",
        status="Open",
        due_date=datetime.now(timezone.utc) + timedelta(hours=due_hours),
    )
    db.add(wo)
    db.flush()
    record_audit_log(
        db,
        "WORK_ORDER_AUTO_CREATED",
        "work_order",
        str(wo.id),
        None,
        {"work_order_number": wo.work_order_number, "alert_id": alert.id, "asset_id": asset.id},
    )
    create_notifications_for_roles(
        db,
        roles=["admin", "maintenance_manager"],
        notification_type="work_order_created",
        title=f"Auto Work Order {wo.work_order_number}",
        message=f"Created for {asset.asset_code}: {wo.title}",
        entity_type="work_order",
        entity_id=wo.id,
        dedup_key=f"wo_created:{wo.id}",
    )
    return wo


def upsert_alert(
    db: Session,
    asset: Asset,
    alert_type: str,
    issue_key: str,
    severity: str,
    title: str,
    description: str,
    triggering_sensor: Optional[Dict[str, Any]] = None,
    recommendation_text: Optional[str] = None,
) -> Alert:
    """
    Create or deduplicate an alert by (asset_id, issue_key) among unresolved alerts (Open/Acknowledged).
    When an issue is resolved and later recurs, a genuinely new alert is created.
    """
    now = datetime.now(timezone.utc)
    existing = (
        db.query(Alert)
        .filter(
            Alert.asset_id == asset.id,
            Alert.issue_key == issue_key,
            Alert.status.in_(["Open", "Acknowledged"]),
        )
        .order_by(Alert.created_at.desc())
        .first()
    )

    if existing:
        existing.occurrence_count += 1
        existing.last_triggered_at = now
        existing.description = description
        if triggering_sensor:
            existing.triggering_sensor = triggering_sensor
        if SEVERITY_RANK.get(severity, 0) > SEVERITY_RANK.get(existing.severity, 0):
            existing.severity = severity
            existing.title = title
        alert = existing
    else:
        alert = Alert(
            asset_id=asset.id,
            alert_type=alert_type,
            issue_key=issue_key,
            severity=severity,
            title=title,
            description=description,
            triggering_sensor=triggering_sensor,
            occurrence_count=1,
            status="Open",
            last_triggered_at=now,
        )
        db.add(alert)
        db.flush()
        record_audit_log(
            db,
            "ALERT_CREATED",
            "alert",
            str(alert.id),
            None,
            {"asset_code": asset.asset_code, "alert_type": alert_type, "severity": severity},
        )
        if severity == "Critical" or alert_type == "stale_sensor":
            create_notifications_for_roles(
                db,
                roles=["admin", "maintenance_manager"],
                notification_type="critical_alert" if severity == "Critical" else "stale_telemetry",
                title=title,
                message=description,
                entity_type="asset",
                entity_id=asset.id,
                dedup_key=f"alert:{issue_key}",
            )

    if alert.severity == "Critical":
        _ensure_auto_work_order(db, alert, asset, recommendation_text)

    return alert


def evaluate_alerts_for_asset(
    db: Session,
    asset: Asset,
    health_score: float,
    failure_probability: float,
    latest_values: Dict[str, float],
    sensor_limits: Dict[str, tuple[float, float, float]],
    recommendation_text: Optional[str] = None,
    is_stale: bool = False,
) -> List[Alert]:
    """
    Evaluate all alert conditions for an asset after sensor ingestion / ML prediction.
    `sensor_limits` maps sensor_type -> (normal_max, warning_max, critical_max).
    """
    triggered: List[Alert] = []

    if health_score < 50.0:
        triggered.append(
            upsert_alert(
                db=db,
                asset=asset,
                alert_type="critical_health",
                issue_key=f"asset:{asset.id}:critical_health",
                severity="Critical",
                title=f"Critical Asset Health on {asset.asset_code}",
                description=f"{asset.asset_code} health score dropped to {health_score:.1f}/100 (threshold < 50).",
                triggering_sensor={"health_score": health_score, "latest_values": latest_values},
                recommendation_text=recommendation_text,
            )
        )
    elif health_score < 70.0:
        triggered.append(
            upsert_alert(
                db=db,
                asset=asset,
                alert_type="health_threshold",
                issue_key=f"asset:{asset.id}:health_threshold",
                severity="High" if health_score < 60.0 else "Medium",
                title=f"Degrading Asset Health on {asset.asset_code}",
                description=f"{asset.asset_code} health score fell to {health_score:.1f}/100 (Watch threshold < 70).",
                triggering_sensor={"health_score": health_score, "latest_values": latest_values},
                recommendation_text=recommendation_text,
            )
        )

    if failure_probability >= 0.70:
        sev = "Critical" if failure_probability >= 0.80 else "High"
        triggered.append(
            upsert_alert(
                db=db,
                asset=asset,
                alert_type="failure_probability",
                issue_key=f"asset:{asset.id}:failure_probability",
                severity=sev,
                title=f"Elevated Failure Risk on {asset.asset_code}",
                description=(
                    f"ML failure probability reached {failure_probability * 100:.1f}% "
                    f"(threshold >= 70%)."
                ),
                triggering_sensor={"failure_probability": failure_probability},
                recommendation_text=recommendation_text,
            )
        )

    for sensor_type, val in latest_values.items():
        if sensor_type not in sensor_limits or sensor_type == "runtime_hours":
            continue
        _n_max, warn_max, crit_max = sensor_limits[sensor_type]
        if val >= crit_max:
            triggered.append(
                upsert_alert(
                    db=db,
                    asset=asset,
                    alert_type="sensor_limit",
                    issue_key=f"asset:{asset.id}:sensor_limit:{sensor_type}",
                    severity="Critical",
                    title=f"Critical {sensor_type.replace('_', ' ').title()} on {asset.asset_code}",
                    description=(
                        f"{sensor_type.replace('_', ' ').title()} reading of {val:.2f} exceeded "
                        f"critical limit ({crit_max:.2f})."
                    ),
                    triggering_sensor={"sensor_type": sensor_type, "value": val, "critical_max": crit_max},
                    recommendation_text=recommendation_text,
                )
            )
        elif val >= warn_max:
            triggered.append(
                upsert_alert(
                    db=db,
                    asset=asset,
                    alert_type="sensor_limit",
                    issue_key=f"asset:{asset.id}:sensor_limit:{sensor_type}",
                    severity="High",
                    title=f"High {sensor_type.replace('_', ' ').title()} on {asset.asset_code}",
                    description=(
                        f"{sensor_type.replace('_', ' ').title()} reading of {val:.2f} exceeded "
                        f"warning limit ({warn_max:.2f})."
                    ),
                    triggering_sensor={"sensor_type": sensor_type, "value": val, "warning_max": warn_max},
                    recommendation_text=recommendation_text,
                )
            )

    if is_stale:
        triggered.append(
            upsert_alert(
                db=db,
                asset=asset,
                alert_type="stale_sensor",
                issue_key=f"asset:{asset.id}:stale_sensor",
                severity="Medium",
                title=f"Stale Telemetry on {asset.asset_code}",
                description=(
                    f"No recent sensor readings received for {asset.asset_code}. "
                    f"Last reading timestamp: {asset.last_sensor_at.isoformat() if asset.last_sensor_at else 'Never'}."
                ),
                triggering_sensor={
                    "last_sensor_at": asset.last_sensor_at.isoformat() if asset.last_sensor_at else None
                },
            )
        )

    return triggered


def list_alerts(
    db: Session,
    status: Optional[str] = None,
    severity: Optional[str] = None,
    asset_id: Optional[int] = None,
) -> List[Alert]:
    query = db.query(Alert)
    if status:
        query = query.filter(Alert.status == status)
    if severity:
        query = query.filter(Alert.severity == severity)
    if asset_id:
        query = query.filter(Alert.asset_id == asset_id)
    return query.order_by(Alert.last_triggered_at.desc()).all()


def acknowledge_alert(db: Session, alert_id: int, user_id: int) -> Alert:
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise NotFoundError(f"Alert {alert_id} not found.")
    if alert.status == "Open":
        alert.status = "Acknowledged"
        alert.acknowledged_by_id = user_id
        alert.acknowledged_at = datetime.now(timezone.utc)
        record_audit_log(db, "ALERT_ACKNOWLEDGED", "alert", str(alert.id), user_id)
        db.commit()
        db.refresh(alert)
    return alert


def resolve_alert(db: Session, alert_id: int, user_id: int) -> Alert:
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise NotFoundError(f"Alert {alert_id} not found.")
    if alert.status != "Resolved":
        alert.status = "Resolved"
        alert.resolved_by_id = user_id
        alert.resolved_at = datetime.now(timezone.utc)
        record_audit_log(db, "ALERT_RESOLVED", "alert", str(alert.id), user_id)
        db.commit()
        db.refresh(alert)
    return alert


def assign_alert(db: Session, alert_id: int, assignee_id: int, actor_id: int) -> Alert:
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise NotFoundError(f"Alert {alert_id} not found.")
    user = db.query(User).filter(User.id == assignee_id, User.is_active.is_(True)).first()
    if not user:
        raise NotFoundError(f"Assignee user {assignee_id} not found.")
    alert.assigned_to_id = user.id
    record_audit_log(db, "ALERT_ASSIGNED", "alert", str(alert.id), actor_id, {"assigned_to_id": user.id})
    db.commit()
    db.refresh(alert)
    return alert
