from typing import List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models.user import User
from app.schemas.dashboard import (
    DashboardSummaryResponse,
    FailureRiskBucket,
    HealthDistributionBucket,
    HealthTrendPoint,
    MaintenanceActivityPoint,
)
from app.services.dashboard_service import (
    get_dashboard_summary,
    get_failure_risk_distribution,
    get_health_distribution,
    get_health_trends,
    get_maintenance_activity,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
def dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardSummaryResponse:
    return get_dashboard_summary(db)


@router.get("/health-distribution", response_model=List[HealthDistributionBucket])
def dashboard_health_distribution(
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> List[HealthDistributionBucket]:
    return get_health_distribution(db)


@router.get("/health-trends", response_model=List[HealthTrendPoint])
def dashboard_health_trends(
    days: int = Query(default=14, ge=1, le=90),
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> List[HealthTrendPoint]:
    return get_health_trends(db, days=days)


@router.get("/failure-risk-distribution", response_model=List[FailureRiskBucket])
def dashboard_failure_risk(
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> List[FailureRiskBucket]:
    return get_failure_risk_distribution(db)


@router.get("/maintenance-activity", response_model=List[MaintenanceActivityPoint])
def dashboard_maintenance_activity(
    days: int = Query(default=14, ge=1, le=90),
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> List[MaintenanceActivityPoint]:
    return get_maintenance_activity(db, days=days)
