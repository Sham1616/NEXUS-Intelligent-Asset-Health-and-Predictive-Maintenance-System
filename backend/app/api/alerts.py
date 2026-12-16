from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.database.session import get_db
from app.models.user import User
from app.schemas.operations import AlertResponse
from app.services.alert_service import acknowledge_alert, assign_alert, list_alerts, resolve_alert

router = APIRouter(prefix="/alerts", tags=["Alerts"])


def _serialize_alert(alert) -> AlertResponse:
    resp = AlertResponse.model_validate(alert)
    if alert.asset:
        resp.asset_code = alert.asset.asset_code
        resp.asset_name = alert.asset.name
    return resp


@router.get("", response_model=List[AlertResponse])
def get_alerts(
    status: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    asset_id: Optional[int] = Query(default=None),
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> List[AlertResponse]:
    rows = list_alerts(db, status=status, severity=severity, asset_id=asset_id)
    return [_serialize_alert(a) for a in rows]


@router.post("/{alert_id}/acknowledge", response_model=AlertResponse)
@router.patch("/{alert_id}/acknowledge", response_model=AlertResponse)
def post_acknowledge_alert(
    alert_id: int,
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> AlertResponse:
    alert = acknowledge_alert(db, alert_id, current_user.id)
    return _serialize_alert(alert)


@router.post("/{alert_id}/resolve", response_model=AlertResponse)
@router.patch("/{alert_id}/resolve", response_model=AlertResponse)
def post_resolve_alert(
    alert_id: int,
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> AlertResponse:
    alert = resolve_alert(db, alert_id, current_user.id)
    return _serialize_alert(alert)


@router.post("/{alert_id}/assign", response_model=AlertResponse)
def post_assign_alert(
    alert_id: int,
    assignee_id: int = Query(...),
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> AlertResponse:
    alert = assign_alert(db, alert_id, assignee_id, current_user.id)
    return _serialize_alert(alert)
