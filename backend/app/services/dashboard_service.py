from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import List

from sqlalchemy.orm import Session

from app.models.alert import Alert
from app.models.asset import Asset
from app.models.prediction import Prediction
from app.models.work_order import WorkOrder
from app.schemas.dashboard import (
    DashboardSummaryResponse,
    FailureRiskBucket,
    HealthDistributionBucket,
    HealthTrendPoint,
    MaintenanceActivityPoint,
)


def get_dashboard_summary(db: Session) -> DashboardSummaryResponse:
    assets = db.query(Asset).all()
    total = len(assets)
    healthy = sum(1 for a in assets if a.health_score is not None and a.health_score >= 80.0)
    watch = sum(1 for a in assets if a.health_score is not None and 50.0 <= a.health_score < 80.0)
    critical = sum(1 for a in assets if a.health_score is not None and a.health_score < 50.0)
    insufficient = sum(1 for a in assets if a.health_score is None)

    scored = [a.health_score for a in assets if a.health_score is not None]
    avg_health = round(sum(scored) / len(scored), 1) if scored else None

    active_alerts = db.query(Alert).filter(Alert.status.in_(["Open", "Acknowledged"])).count()
    critical_alerts = (
        db.query(Alert)
        .filter(Alert.status.in_(["Open", "Acknowledged"]), Alert.severity == "Critical")
        .count()
    )
    open_wos = db.query(WorkOrder).filter(WorkOrder.status.in_(["Open", "Assigned"])).count()
    in_prog_wos = db.query(WorkOrder).filter(WorkOrder.status == "In Progress").count()

    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    completed_30d = (
        db.query(WorkOrder)
        .filter(WorkOrder.status == "Completed", WorkOrder.completed_at >= cutoff)
        .count()
    )

    return DashboardSummaryResponse(
        total_assets=total,
        healthy_assets=healthy,
        watch_assets=watch,
        critical_assets=critical,
        insufficient_data_assets=insufficient,
        active_alerts=active_alerts,
        critical_alerts=critical_alerts,
        open_work_orders=open_wos,
        in_progress_work_orders=in_prog_wos,
        completed_work_orders_30d=completed_30d,
        average_health_score=avg_health,
    )


def get_health_distribution(db: Session) -> List[HealthDistributionBucket]:
    assets = db.query(Asset).all()
    good = sum(1 for a in assets if a.health_score is not None and a.health_score >= 80.0)
    watch = sum(1 for a in assets if a.health_score is not None and 50.0 <= a.health_score < 80.0)
    critical = sum(1 for a in assets if a.health_score is not None and a.health_score < 50.0)
    pending = sum(1 for a in assets if a.health_score is None)

    return [
        HealthDistributionBucket(label="Good (80-100)", count=good, color="#16A34A"),
        HealthDistributionBucket(label="Watch (50-79)", count=watch, color="#D97706"),
        HealthDistributionBucket(label="Critical (0-49)", count=critical, color="#DC2626"),
        HealthDistributionBucket(label="Insufficient Data", count=pending, color="#64748B"),
    ]


def get_health_trends(db: Session, days: int = 14) -> List[HealthTrendPoint]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    preds = (
        db.query(Prediction)
        .filter(Prediction.predicted_at >= cutoff)
        .order_by(Prediction.predicted_at.asc())
        .all()
    )
    buckets = defaultdict(list)
    for p in preds:
        key = p.predicted_at.strftime("%Y-%m-%d")
        buckets[key].append(p)

    points: List[HealthTrendPoint] = []
    for day_str in sorted(buckets.keys()):
        group = buckets[day_str]
        avg_h = sum(g.health_score for g in group) / len(group)
        avg_f = sum(g.failure_probability for g in group) / len(group)
        points.append(
            HealthTrendPoint(
                timestamp=day_str,
                avg_health_score=round(avg_h, 1),
                avg_failure_probability=round(avg_f * 100.0, 1),
                predictions_count=len(group),
            )
        )
    return points


def get_failure_risk_distribution(db: Session) -> List[FailureRiskBucket]:
    assets = db.query(Asset).all()
    counts = {"Low": 0, "Medium": 0, "High": 0, "Critical": 0}
    for a in assets:
        if a.failure_probability is None:
            continue
        p = a.failure_probability
        if p >= 0.75:
            counts["Critical"] += 1
        elif p >= 0.50:
            counts["High"] += 1
        elif p >= 0.25:
            counts["Medium"] += 1
        else:
            counts["Low"] += 1
    return [FailureRiskBucket(risk_level=k, count=v) for k, v in counts.items()]


def get_maintenance_activity(db: Session, days: int = 14) -> List[MaintenanceActivityPoint]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    wos = (
        db.query(WorkOrder)
        .filter(WorkOrder.status == "Completed", WorkOrder.completed_at >= cutoff)
        .all()
    )
    alerts = (
        db.query(Alert)
        .filter(Alert.status == "Resolved", Alert.resolved_at >= cutoff)
        .all()
    )
    wo_by_day = defaultdict(int)
    al_by_day = defaultdict(int)
    for w in wos:
        if w.completed_at:
            wo_by_day[w.completed_at.strftime("%Y-%m-%d")] += 1
    for al in alerts:
        if al.resolved_at:
            al_by_day[al.resolved_at.strftime("%Y-%m-%d")] += 1

    all_days = sorted(set(wo_by_day.keys()) | set(al_by_day.keys()))
    return [
        MaintenanceActivityPoint(
            period=d,
            work_orders_completed=wo_by_day.get(d, 0),
            alerts_resolved=al_by_day.get(d, 0),
        )
        for d in all_days
    ]
