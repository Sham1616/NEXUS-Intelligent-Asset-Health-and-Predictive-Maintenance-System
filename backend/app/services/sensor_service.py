import csv
import io
import math
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.ml.features import CORE_SENSORS, DEFAULT_SENSOR_SPECS, SENSOR_UNITS
from app.models.asset import Asset
from app.models.sensor import RejectedSensorReading, SensorConfiguration, SensorReading
from app.schemas.sensor import (
    AssetSensorSummaryResponse,
    BulkIngestResult,
    SensorConfigUpdate,
    SensorReadingCreate,
    SensorReadingResponse,
)
from app.services.audit_service import record_audit_log


def ensure_default_sensor_configs(db: Session) -> None:
    """Seed default asset-type specific sensor configurations if missing."""
    existing = {
        (c.asset_type, c.sensor_type) for c in db.query(SensorConfiguration).all()
    }
    added = False
    for asset_type, sensors in DEFAULT_SENSOR_SPECS.items():
        for sensor_type, (unit, min_v, max_v, n_min, n_max, w_max, c_max) in sensors.items():
            if (asset_type, sensor_type) not in existing:
                db.add(
                    SensorConfiguration(
                        asset_type=asset_type,
                        sensor_type=sensor_type,
                        unit=unit,
                        min_valid=min_v,
                        max_valid=max_v,
                        normal_min=n_min,
                        normal_max=n_max,
                        warning_max=w_max,
                        critical_max=c_max,
                        stale_threshold_minutes=60,
                    )
                )
                added = True
    if added:
        db.commit()


def get_asset_sensor_configs(db: Session, asset_type: str) -> Dict[str, SensorConfiguration]:
    ensure_default_sensor_configs(db)
    rows = db.query(SensorConfiguration).filter(SensorConfiguration.asset_type == asset_type).all()
    return {r.sensor_type: r for r in rows}


def list_all_sensor_configs(db: Session) -> List[SensorConfiguration]:
    ensure_default_sensor_configs(db)
    return (
        db.query(SensorConfiguration)
        .order_by(SensorConfiguration.asset_type.asc(), SensorConfiguration.sensor_type.asc())
        .all()
    )


def update_sensor_config(
    db: Session, config_id: int, payload: SensorConfigUpdate, user_id: int
) -> SensorConfiguration:
    cfg = db.query(SensorConfiguration).filter(SensorConfiguration.id == config_id).first()
    if not cfg:
        raise NotFoundError(f"Sensor configuration {config_id} not found.")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(cfg, k, v)
    if cfg.min_valid >= cfg.max_valid:
        raise ValidationError("min_valid must be strictly less than max_valid.")
    if not (cfg.normal_min <= cfg.normal_max <= cfg.warning_max <= cfg.critical_max):
        raise ValidationError("Thresholds must follow: normal_min <= normal_max <= warning_max <= critical_max.")
    record_audit_log(db, "SENSOR_CONFIG_UPDATED", "sensor_configuration", str(cfg.id), user_id, data)
    db.commit()
    db.refresh(cfg)
    return cfg


def _resolve_asset(db: Session, asset_id: Optional[int], asset_code: Optional[str]) -> Asset:
    if asset_id is not None:
        asset = db.query(Asset).filter(Asset.id == asset_id).first()
        if asset:
            return asset
    if asset_code:
        asset = db.query(Asset).filter(Asset.asset_code == asset_code.strip().upper()).first()
        if asset:
            return asset
    raise NotFoundError("Target asset could not be resolved from asset_id or asset_code.")


def _log_rejected(
    db: Session,
    asset: Optional[Asset],
    asset_code: Optional[str],
    sensor_type: str,
    raw_value: Any,
    unit: Optional[str],
    timestamp: Optional[datetime],
    data_source: str,
    reason: str,
) -> None:
    db.add(
        RejectedSensorReading(
            asset_id=asset.id if asset else None,
            asset_code=asset.asset_code if asset else asset_code,
            sensor_type=sensor_type,
            raw_value=str(raw_value)[:100],
            unit=unit,
            timestamp=timestamp,
            data_source=data_source,
            rejection_reason=reason,
        )
    )


def _normalize_ts(ts: Optional[datetime]) -> datetime:
    if ts is None:
        return datetime.now(timezone.utc)
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def _validate_and_store_reading(
    db: Session,
    payload: SensorReadingCreate,
    configs_cache: Dict[str, Dict[str, SensorConfiguration]],
) -> Tuple[Optional[SensorReading], Optional[str], bool]:
    """
    Validate and insert a single reading without committing.
    Returns (reading_or_none, error_reason_or_none, is_duplicate).
    """
    settings = get_settings()
    try:
        asset = _resolve_asset(db, payload.asset_id, payload.asset_code)
    except NotFoundError as exc:
        _log_rejected(
            db,
            None,
            payload.asset_code,
            payload.sensor_type,
            payload.value,
            payload.unit,
            payload.timestamp,
            payload.data_source,
            exc.message,
        )
        return None, exc.message, False

    if asset.asset_type not in configs_cache:
        configs_cache[asset.asset_type] = get_asset_sensor_configs(db, asset.asset_type)
    cfg = configs_cache[asset.asset_type].get(payload.sensor_type)

    val = payload.value
    if val is None or math.isnan(val) or math.isinf(val):
        reason = "Sensor value is missing or non-finite."
        _log_rejected(db, asset, asset.asset_code, payload.sensor_type, val, payload.unit, payload.timestamp, payload.data_source, reason)
        return None, reason, False

    ts = _normalize_ts(payload.timestamp)
    now = datetime.now(timezone.utc)

    # Reject impossible future timestamps (> 5 min ahead)
    if ts > now + timedelta(minutes=5):
        reason = f"Timestamp {ts.isoformat()} is in the future."
        _log_rejected(db, asset, asset.asset_code, payload.sensor_type, val, payload.unit, ts, payload.data_source, reason)
        return None, reason, False

    unit = payload.unit or (cfg.unit if cfg else SENSOR_UNITS.get(payload.sensor_type, ""))

    # Asset-specific physical operating bounds
    if cfg:
        if val < cfg.min_valid or val > cfg.max_valid:
            reason = (
                f"Invalid {payload.sensor_type} reading {val} {unit} for {asset.asset_type}: "
                f"outside physical operating bounds [{cfg.min_valid}, {cfg.max_valid}] {cfg.unit}."
            )
            _log_rejected(db, asset, asset.asset_code, payload.sensor_type, val, unit, ts, payload.data_source, reason)
            return None, reason, False

    # Runtime hours cannot decrease significantly compared to latest reading
    if payload.sensor_type == "runtime_hours":
        latest_rt = (
            db.query(SensorReading)
            .filter(SensorReading.asset_id == asset.id, SensorReading.sensor_type == "runtime_hours")
            .order_by(SensorReading.timestamp.desc())
            .first()
        )
        if latest_rt and ts >= _normalize_ts(latest_rt.timestamp) and val < latest_rt.value - 1.0:
            reason = f"Runtime hours ({val}) cannot decrease below prior reading ({latest_rt.value})."
            _log_rejected(db, asset, asset.asset_code, payload.sensor_type, val, unit, ts, payload.data_source, reason)
            return None, reason, False

    # Deduplicate exact (asset_id, sensor_type, timestamp)
    duplicate = (
        db.query(SensorReading)
        .filter(
            SensorReading.asset_id == asset.id,
            SensorReading.sensor_type == payload.sensor_type,
            SensorReading.timestamp == ts,
        )
        .first()
    )
    if duplicate:
        return None, f"Duplicate reading ignored for {asset.asset_code}/{payload.sensor_type} at {ts.isoformat()}.", True

    # Flag delayed/late readings
    is_late = (now - ts) > timedelta(minutes=settings.DELAYED_READING_MINUTES)
    if asset.last_sensor_at is not None:
        last_ts = asset.last_sensor_at
        if last_ts.tzinfo is None:
            last_ts = last_ts.replace(tzinfo=timezone.utc)
        if ts < last_ts - timedelta(minutes=1):
            is_late = True

    is_anomaly = False
    if cfg and payload.sensor_type != "runtime_hours":
        if val > cfg.warning_max or (payload.sensor_type == "pressure" and val < cfg.normal_min):
            is_anomaly = True

    reading = SensorReading(
        asset_id=asset.id,
        sensor_type=payload.sensor_type,
        value=round(float(val), 4),
        unit=unit,
        timestamp=ts,
        data_source=payload.data_source,
        is_anomaly=is_anomaly,
        is_late=is_late,
    )
    db.add(reading)

    if asset.last_sensor_at is None:
        asset.last_sensor_at = ts
    else:
        existing_last = asset.last_sensor_at
        if existing_last.tzinfo is None:
            existing_last = existing_last.replace(tzinfo=timezone.utc)
        if ts > existing_last:
            asset.last_sensor_at = ts

    return reading, None, False


def ingest_single_reading(
    db: Session,
    payload: SensorReadingCreate,
    run_prediction: bool = True,
) -> SensorReading:
    from app.services.prediction_service import run_prediction_for_asset

    configs_cache: Dict[str, Dict[str, SensorConfiguration]] = {}
    reading, err, is_dup = _validate_and_store_reading(db, payload, configs_cache)
    if is_dup:
        db.commit()
        raise ConflictError(err or "Duplicate sensor reading.")
    if err or reading is None:
        db.commit()
        raise ValidationError(err or "Invalid sensor reading.")

    db.commit()
    db.refresh(reading)

    if run_prediction:
        run_prediction_for_asset(db, reading.asset_id, raise_if_missing_model=False)

    return reading


def ingest_bulk_readings(
    db: Session,
    readings: List[SensorReadingCreate],
    run_prediction: bool = True,
) -> BulkIngestResult:
    from app.services.prediction_service import run_prediction_for_asset

    configs_cache: Dict[str, Dict[str, SensorConfiguration]] = {}
    accepted: List[SensorReading] = []
    errors: List[Dict[str, Any]] = []
    duplicate_count = 0
    late_count = 0
    touched_assets = set()

    for idx, item in enumerate(readings):
        reading, err, is_dup = _validate_and_store_reading(db, item, configs_cache)
        if is_dup:
            duplicate_count += 1
            errors.append({"index": idx, "type": "duplicate", "reason": err})
        elif err or reading is None:
            errors.append({"index": idx, "type": "validation_error", "reason": err})
        else:
            accepted.append(reading)
            touched_assets.add(reading.asset_id)
            if reading.is_late:
                late_count += 1

    db.commit()
    for r in accepted:
        db.refresh(r)

    preds_triggered = 0
    if run_prediction:
        for asset_id in touched_assets:
            res = run_prediction_for_asset(db, asset_id, raise_if_missing_model=False)
            if res and res.status == "ready":
                preds_triggered += 1

    return BulkIngestResult(
        accepted_count=len(accepted),
        rejected_count=len(errors) - duplicate_count,
        duplicate_count=duplicate_count,
        late_count=late_count,
        accepted=[SensorReadingResponse.model_validate(r) for r in accepted],
        errors=errors,
        predictions_triggered=preds_triggered,
    )


def ingest_csv(db: Session, file_bytes: bytes, filename: str) -> BulkIngestResult:
    settings = get_settings()
    if len(file_bytes) == 0:
        raise ValidationError("Uploaded CSV file is empty.")
    if len(file_bytes) > settings.MAX_CSV_UPLOAD_BYTES:
        raise ValidationError("Uploaded CSV exceeds maximum allowed size (5 MB).")
    if not filename.lower().endswith(".csv"):
        raise ValidationError("Only .csv files are accepted for sensor CSV upload.")

    try:
        text = file_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationError("CSV file must be valid UTF-8 text.") from exc

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValidationError("CSV file is missing a header row.")

    normalized_headers = {h.strip().lower() for h in reader.fieldnames if h}
    has_asset_col = "asset_code" in normalized_headers or "asset_id" in normalized_headers
    required = {"sensor_type", "value"}
    if not has_asset_col or not required.issubset(normalized_headers):
        raise ValidationError(
            "Invalid CSV headers. Required columns: (asset_code or asset_id), sensor_type, value. Optional: unit, timestamp."
        )

    rows = list(reader)
    if not rows:
        raise ValidationError("CSV file contains headers but no data rows.")

    configs_cache: Dict[str, Dict[str, SensorConfiguration]] = {}
    parsed_readings: List[SensorReadingCreate] = []
    pre_errors: List[Dict[str, Any]] = []

    for row_num, raw_row in enumerate(rows, start=2):
        row = {k.strip().lower(): (v.strip() if isinstance(v, str) else "") for k, v in raw_row.items() if k}
        sensor_type = row.get("sensor_type", "")
        raw_val = row.get("value", "")
        asset_code = row.get("asset_code") or None
        raw_asset_id = row.get("asset_id") or None
        unit = row.get("unit") or None
        raw_ts = row.get("timestamp") or None

        if not sensor_type or raw_val == "":
            reason = f"Row {row_num}: Missing required sensor_type or value."
            _log_rejected(db, None, asset_code, sensor_type or "unknown", raw_val, unit, None, "csv", reason)
            pre_errors.append({"row": row_num, "type": "missing_value", "reason": reason})
            continue

        try:
            num_val = float(raw_val)
            if math.isnan(num_val) or math.isinf(num_val):
                raise ValueError("Non-finite")
        except ValueError:
            reason = f"Row {row_num}: Invalid numeric value '{raw_val}'."
            _log_rejected(db, None, asset_code, sensor_type, raw_val, unit, None, "csv", reason)
            pre_errors.append({"row": row_num, "type": "invalid_number", "reason": reason})
            continue

        parsed_ts: Optional[datetime] = None
        if raw_ts:
            try:
                parsed_ts = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
            except ValueError:
                reason = f"Row {row_num}: Invalid ISO timestamp '{raw_ts}'."
                _log_rejected(db, None, asset_code, sensor_type, raw_val, unit, None, "csv", reason)
                pre_errors.append({"row": row_num, "type": "invalid_timestamp", "reason": reason})
                continue

        asset_id_int: Optional[int] = None
        if raw_asset_id:
            try:
                asset_id_int = int(raw_asset_id)
            except ValueError:
                reason = f"Row {row_num}: Invalid integer asset_id '{raw_asset_id}'."
                _log_rejected(db, None, asset_code, sensor_type, raw_val, unit, parsed_ts, "csv", reason)
                pre_errors.append({"row": row_num, "type": "invalid_asset_id", "reason": reason})
                continue

        try:
            item = SensorReadingCreate(
                asset_id=asset_id_int,
                asset_code=asset_code,
                sensor_type=sensor_type,  # type: ignore[arg-type]
                value=num_val,
                unit=unit,
                timestamp=parsed_ts,
                data_source="csv",
            )
            parsed_readings.append(item)
        except Exception as exc:
            reason = f"Row {row_num}: {exc}"
            _log_rejected(db, None, asset_code, sensor_type, raw_val, unit, parsed_ts, "csv", reason)
            pre_errors.append({"row": row_num, "type": "schema_error", "reason": reason})

    db.commit()

    if parsed_readings:
        bulk_res = ingest_bulk_readings(db, parsed_readings, run_prediction=True)
        bulk_res.rejected_count += len(pre_errors)
        bulk_res.errors = pre_errors + bulk_res.errors
        return bulk_res

    return BulkIngestResult(
        accepted_count=0,
        rejected_count=len(pre_errors),
        duplicate_count=0,
        late_count=0,
        accepted=[],
        errors=pre_errors,
        predictions_triggered=0,
    )


def get_asset_sensor_summary(db: Session, asset_id: int) -> AssetSensorSummaryResponse:
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise NotFoundError(f"Asset {asset_id} not found.")

    configs = get_asset_sensor_configs(db, asset.asset_type)
    stale_mins = next(iter(configs.values())).stale_threshold_minutes if configs else 60
    now = datetime.now(timezone.utc)

    latest_map: Dict[str, SensorReadingResponse] = {}
    for sensor_type in list(CORE_SENSORS) + ["runtime_hours"]:
        row = (
            db.query(SensorReading)
            .filter(SensorReading.asset_id == asset.id, SensorReading.sensor_type == sensor_type)
            .order_by(SensorReading.timestamp.desc())
            .first()
        )
        if row:
            latest_map[sensor_type] = SensorReadingResponse.model_validate(row)

    missing_core = [s for s in CORE_SENSORS if s not in latest_map]

    is_stale = False
    stale_reason = None
    if asset.last_sensor_at is None:
        is_stale = True
        stale_reason = "No sensor readings have been received for this asset yet."
    else:
        last_ts = asset.last_sensor_at
        if last_ts.tzinfo is None:
            last_ts = last_ts.replace(tzinfo=timezone.utc)
        age_minutes = (now - last_ts).total_seconds() / 60.0
        if age_minutes > stale_mins:
            is_stale = True
            stale_reason = (
                f"Last sensor reading was {age_minutes:.0f} minutes ago "
                f"(threshold: {stale_mins} minutes)."
            )

    rejected_count = (
        db.query(RejectedSensorReading)
        .filter(RejectedSensorReading.asset_id == asset.id)
        .count()
    )

    return AssetSensorSummaryResponse(
        asset_id=asset.id,
        asset_code=asset.asset_code,
        asset_type=asset.asset_type,
        last_sensor_at=asset.last_sensor_at,
        is_stale=is_stale,
        stale_reason=stale_reason,
        latest_readings=latest_map,
        missing_core_sensors=missing_core,
        rejected_recent_count=rejected_count,
    )


def get_sensor_history(
    db: Session,
    asset_id: int,
    sensor_type: Optional[str] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    limit: int = 200,
) -> List[SensorReading]:
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise NotFoundError(f"Asset {asset_id} not found.")

    query = db.query(SensorReading).filter(SensorReading.asset_id == asset_id)
    if sensor_type:
        query = query.filter(SensorReading.sensor_type == sensor_type)
    if start_time:
        query = query.filter(SensorReading.timestamp >= _normalize_ts(start_time))
    if end_time:
        query = query.filter(SensorReading.timestamp <= _normalize_ts(end_time))

    return query.order_by(SensorReading.timestamp.desc()).limit(limit).all()


def get_rejected_readings(
    db: Session, asset_id: Optional[int] = None, limit: int = 50
) -> List[RejectedSensorReading]:
    query = db.query(RejectedSensorReading)
    if asset_id:
        query = query.filter(RejectedSensorReading.asset_id == asset_id)
    return query.order_by(RejectedSensorReading.created_at.desc()).limit(limit).all()
