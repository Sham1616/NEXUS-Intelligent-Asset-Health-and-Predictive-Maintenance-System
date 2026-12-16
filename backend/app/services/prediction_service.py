from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.ml.features import ALL_SENSORS, CORE_SENSORS
from app.ml.predictor import ModelUnavailableError, ml_predictor
from app.models.asset import Asset
from app.models.prediction import Prediction
from app.models.sensor import SensorReading
from app.models.work_order import MaintenanceRecord
from app.schemas.prediction import ContributingFactor, PredictionResponse
from app.services.alert_service import evaluate_alerts_for_asset, upsert_alert
from app.services.recommendation_service import generate_recommendation
from app.services.sensor_service import get_asset_sensor_configs


def _compute_sensor_trends(db: Session, asset_id: int) -> Tuple[Dict[str, float], Dict[str, float], int]:
    """
    Return (latest_values, trends_per_sensor, total_readings_count).
    Trend is average step change across up to 5 most recent readings per sensor.
    """
    latest_values: Dict[str, float] = {}
    trends: Dict[str, float] = {}

    total_count = db.query(SensorReading).filter(SensorReading.asset_id == asset_id).count()

    for sensor in ALL_SENSORS:
        rows = (
            db.query(SensorReading)
            .filter(SensorReading.asset_id == asset_id, SensorReading.sensor_type == sensor)
            .order_by(SensorReading.timestamp.desc())
            .limit(5)
            .all()
        )
        if not rows:
            continue
        latest_values[sensor] = float(rows[0].value)
        if len(rows) >= 2:
            ordered = list(reversed(rows))
            diffs = [ordered[i + 1].value - ordered[i].value for i in range(len(ordered) - 1)]
            trends[sensor] = round(sum(diffs) / len(diffs), 4)
        else:
            trends[sensor] = 0.0

    return latest_values, trends, total_count


def _build_insufficient_response(
    asset: Asset,
    missing_core: List[str],
    total_count: int,
    reason: str,
) -> PredictionResponse:
    return PredictionResponse(
        id=None,
        asset_id=asset.id,
        asset_code=asset.asset_code,
        asset_name=asset.name,
        asset_type=asset.asset_type,
        status="insufficient_data",
        status_message=reason,
        health_score=None,
        health_status=None,
        failure_probability=None,
        failure_risk_label=None,
        predicted_rul_days=None,
        model_version=None,
        explanation_method=None,
        contributing_factors=[],
        recommendation_text=(
            f"Waiting for baseline telemetry on {asset.asset_code}. "
            f"Missing core sensors: {', '.join(missing_core) if missing_core else 'none'}."
        ),
        recommendation_source="rule_based",
        data_window_count=total_count,
        is_stale=False,
        last_sensor_at=asset.last_sensor_at,
        predicted_at=None,
    )


def run_prediction_for_asset(
    db: Session,
    asset_id: int,
    raise_if_missing_model: bool = True,
) -> PredictionResponse:
    settings = get_settings()
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise NotFoundError(f"Asset {asset_id} not found.")

    latest_values, trends, total_count = _compute_sensor_trends(db, asset.id)
    present_core = [s for s in CORE_SENSORS if s in latest_values]
    missing_core = [s for s in CORE_SENSORS if s not in latest_values]

    if total_count < settings.MIN_PREDICTION_READINGS or len(present_core) < settings.MIN_DISTINCT_CORE_SENSORS:
        asset.prediction_status = "insufficient_data"
        asset.health_score = None
        asset.failure_probability = None
        asset.predicted_rul_days = None
        db.commit()
        reason = (
            f"Insufficient sensor history ({total_count} readings, {len(present_core)}/{len(CORE_SENSORS)} core sensors). "
            f"Prediction unavailable until at least {settings.MIN_PREDICTION_READINGS} readings across "
            f"{settings.MIN_DISTINCT_CORE_SENSORS} core sensors arrive."
        )
        return _build_insufficient_response(asset, missing_core, total_count, reason)

    configs = get_asset_sensor_configs(db, asset.asset_type)
    stale_mins = next(iter(configs.values())).stale_threshold_minutes if configs else settings.STALE_THRESHOLD_MINUTES
    now = datetime.now(timezone.utc)

    is_stale = False
    if asset.last_sensor_at is not None:
        last_ts = asset.last_sensor_at
        if last_ts.tzinfo is None:
            last_ts = last_ts.replace(tzinfo=timezone.utc)
        if (now - last_ts) > timedelta(minutes=stale_mins):
            is_stale = True
    else:
        is_stale = True

    specs_map = {
        s: (cfg.normal_min, cfg.normal_max, cfg.warning_max, cfg.critical_max)
        for s, cfg in configs.items()
    }

    try:
        ml_result = ml_predictor.predict(
            asset_type=asset.asset_type,
            latest_values=latest_values,
            trends=trends,
            specs=specs_map,
        )
    except ModelUnavailableError:
        if raise_if_missing_model:
            raise
        return _build_insufficient_response(
            asset,
            missing_core,
            total_count,
            "ML model artifacts are not loaded yet. Run model training to enable predictions.",
        )

    recent_maint = (
        db.query(MaintenanceRecord)
        .filter(MaintenanceRecord.asset_id == asset.id)
        .order_by(MaintenanceRecord.performed_at.desc())
        .first()
    )

    rec_text, rec_source = generate_recommendation(
        asset=asset,
        latest_values=latest_values,
        health_score=ml_result["health_score"],
        failure_probability=ml_result["failure_probability"],
        contributing_factors=ml_result["contributing_factors"],
        recent_maintenance=recent_maint,
    )

    prediction = Prediction(
        asset_id=asset.id,
        health_score=ml_result["health_score"],
        health_status=ml_result["health_status"],
        failure_probability=ml_result["failure_probability"],
        failure_risk_label=ml_result["failure_risk_label"],
        predicted_rul_days=ml_result["predicted_rul_days"],
        model_version=ml_result["model_version"],
        explanation_method=ml_result["explanation_method"],
        contributing_factors=ml_result["contributing_factors"],
        recommendation_text=rec_text,
        recommendation_source=rec_source,
        data_window_count=total_count,
        is_stale=is_stale,
    )
    db.add(prediction)

    asset.health_score = ml_result["health_score"]
    asset.failure_probability = ml_result["failure_probability"]
    asset.predicted_rul_days = ml_result["predicted_rul_days"]
    asset.prediction_status = "stale_data" if is_stale else "ready"
    if asset.operational_status not in ("Maintenance", "Offline"):
        if ml_result["health_score"] < 50.0:
            asset.operational_status = "Critical"
        elif ml_result["health_score"] < 80.0:
            asset.operational_status = "Degraded"
        else:
            asset.operational_status = "Operational"

    sensor_limits = {
        s: (cfg.normal_max, cfg.warning_max, cfg.critical_max) for s, cfg in configs.items()
    }
    evaluate_alerts_for_asset(
        db=db,
        asset=asset,
        health_score=ml_result["health_score"],
        failure_probability=ml_result["failure_probability"],
        latest_values=latest_values,
        sensor_limits=sensor_limits,
        recommendation_text=rec_text,
        is_stale=is_stale,
    )

    db.commit()
    db.refresh(prediction)

    return _to_prediction_response(asset, prediction)


def _to_prediction_response(asset: Asset, prediction: Prediction) -> PredictionResponse:
    now = datetime.now(timezone.utc)
    stale_now = prediction.is_stale
    if asset.last_sensor_at is not None:
        last_ts = asset.last_sensor_at
        if last_ts.tzinfo is None:
            last_ts = last_ts.replace(tzinfo=timezone.utc)
        if (now - last_ts) > timedelta(minutes=get_settings().STALE_THRESHOLD_MINUTES):
            stale_now = True

    status = "stale_data" if stale_now else "ready"
    status_msg = (
        f"Warning: Sensor telemetry is stale (last received {asset.last_sensor_at.isoformat()})."
        if stale_now and asset.last_sensor_at
        else None
    )

    return PredictionResponse(
        id=prediction.id,
        asset_id=asset.id,
        asset_code=asset.asset_code,
        asset_name=asset.name,
        asset_type=asset.asset_type,
        status=status,
        status_message=status_msg,
        health_score=prediction.health_score,
        health_status=prediction.health_status,
        failure_probability=prediction.failure_probability,
        failure_risk_label=prediction.failure_risk_label,
        predicted_rul_days=prediction.predicted_rul_days,
        model_version=prediction.model_version,
        explanation_method=prediction.explanation_method,
        contributing_factors=[ContributingFactor(**f) for f in (prediction.contributing_factors or [])],
        recommendation_text=prediction.recommendation_text,
        recommendation_source=prediction.recommendation_source,
        data_window_count=prediction.data_window_count,
        is_stale=stale_now,
        last_sensor_at=asset.last_sensor_at,
        predicted_at=prediction.predicted_at,
    )


def get_latest_prediction_for_asset(db: Session, asset_id: int) -> PredictionResponse:
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise NotFoundError(f"Asset {asset_id} not found.")

    latest = (
        db.query(Prediction)
        .filter(Prediction.asset_id == asset_id)
        .order_by(Prediction.predicted_at.desc())
        .first()
    )
    if not latest:
        latest_vals, _, total_count = _compute_sensor_trends(db, asset.id)
        missing_core = [s for s in CORE_SENSORS if s not in latest_vals]
        return _build_insufficient_response(
            asset,
            missing_core,
            total_count,
            "Insufficient data: waiting for sensor readings before generating a prediction.",
        )

    # Check if sensor became stale since prediction was generated
    now = datetime.now(timezone.utc)
    if asset.last_sensor_at is not None:
        last_ts = asset.last_sensor_at
        if last_ts.tzinfo is None:
            last_ts = last_ts.replace(tzinfo=timezone.utc)
        if (now - last_ts) > timedelta(minutes=get_settings().STALE_THRESHOLD_MINUTES):
            upsert_alert(
                db=db,
                asset=asset,
                alert_type="stale_sensor",
                issue_key=f"asset:{asset.id}:stale_sensor",
                severity="Medium",
                title=f"Stale Telemetry on {asset.asset_code}",
                description=f"Last sensor reading for {asset.asset_code} was received at {last_ts.isoformat()}.",
                triggering_sensor={"last_sensor_at": last_ts.isoformat()},
            )
            asset.prediction_status = "stale_data"
            db.commit()

    return _to_prediction_response(asset, latest)


def list_all_latest_predictions(db: Session) -> List[PredictionResponse]:
    assets = db.query(Asset).order_by(Asset.id.asc()).all()
    return [get_latest_prediction_for_asset(db, a.id) for a in assets]
