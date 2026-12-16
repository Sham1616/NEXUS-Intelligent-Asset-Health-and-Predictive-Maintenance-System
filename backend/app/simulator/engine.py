import logging
import random
import threading
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from app.database.session import SessionLocal
from app.ml.features import ALL_SENSORS
from app.models.asset import Asset
from app.models.sensor import SensorReading
from app.schemas.dashboard import SimulatorStatusResponse
from app.schemas.sensor import SensorReadingCreate
from app.services.sensor_service import ingest_bulk_readings
from app.simulator.profiles import generate_progressive_readings

logger = logging.getLogger("nexus.simulator")


class SensorSimulatorManager:
    """Manages manual single-cycle and background continuous sensor simulation."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running = False
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._interval_seconds = 15
        self._cycles_completed = 0
        self._last_run_at: Optional[datetime] = None
        self._last_readings_generated = 0
        self._last_error: Optional[str] = None
        self._consecutive_errors = 0
        self._asset_ids: Optional[List[int]] = None
        self._step_counters: Dict[int, int] = {}

    def _get_previous_values(self, db: Session, asset_id: int) -> Dict[str, float]:
        prev: Dict[str, float] = {}
        for s in ALL_SENSORS:
            row = (
                db.query(SensorReading)
                .filter(SensorReading.asset_id == asset_id, SensorReading.sensor_type == s)
                .order_by(SensorReading.timestamp.desc())
                .first()
            )
            if row:
                prev[s] = float(row.value)
        return prev

    def run_once(
        self,
        db: Optional[Session] = None,
        asset_ids: Optional[List[int]] = None,
    ) -> int:
        own_session = db is None
        session = db or SessionLocal()
        try:
            query = session.query(Asset).filter(Asset.operational_status != "Offline")
            target_ids = asset_ids or self._asset_ids
            if target_ids:
                query = query.filter(Asset.id.in_(target_ids))
            assets = query.order_by(Asset.id.asc()).all()

            now = datetime.now(timezone.utc)
            readings_batch: List[SensorReadingCreate] = []

            for asset in assets:
                step = self._step_counters.get(asset.id, 0) + 1
                self._step_counters[asset.id] = step
                profile = asset.simulation_profile or "healthy"
                prev_vals = self._get_previous_values(session, asset.id)
                generated = generate_progressive_readings(
                    asset_type=asset.asset_type,
                    profile=profile,
                    previous_values=prev_vals,
                    step_index=step,
                )

                # Dedicated stale_delayed behaviour: backdated timestamps + intermittent skipped sensors
                if profile == "stale_delayed":
                    reading_ts = now - timedelta(minutes=random.randint(90, 150))
                    skipped = "pressure" if step % 2 == 0 else "vibration"
                    generated.pop(skipped, None)
                else:
                    reading_ts = now

                for sensor_type, val in generated.items():
                    readings_batch.append(
                        SensorReadingCreate(
                            asset_id=asset.id,
                            sensor_type=sensor_type,  # type: ignore[arg-type]
                            value=val,
                            timestamp=reading_ts,
                            data_source="simulator",
                        )
                    )

            if readings_batch:
                result = ingest_bulk_readings(session, readings_batch, run_prediction=True)
                count = result.accepted_count
            else:
                count = 0

            with self._lock:
                self._cycles_completed += 1
                self._last_run_at = now
                self._last_readings_generated = count
                self._last_error = None
                self._consecutive_errors = 0

            return count
        except Exception as exc:
            logger.exception("Simulator cycle failed: %s", exc)
            try:
                session.rollback()
            except Exception:
                pass
            with self._lock:
                self._last_error = str(exc)
                self._consecutive_errors += 1
            raise
        finally:
            if own_session:
                session.close()

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.run_once()
            except Exception:
                # Error already logged and recorded in _last_error; continue loop to recover
                pass
            if self._stop_event.wait(timeout=self._interval_seconds):
                break

    def start(self, interval_seconds: int = 15, asset_ids: Optional[List[int]] = None) -> SimulatorStatusResponse:
        with self._lock:
            self._interval_seconds = max(3, min(3600, interval_seconds))
            self._asset_ids = asset_ids
            if not self._running:
                self._stop_event.clear()
                self._running = True
                self._thread = threading.Thread(target=self._loop, daemon=True, name="nexus-sensor-sim")
                self._thread.start()
        return self.status()

    def stop(self) -> SimulatorStatusResponse:
        with self._lock:
            self._running = False
            self._stop_event.set()
            thread = self._thread
            self._thread = None
        if thread and thread.is_alive():
            thread.join(timeout=2.0)
        return self.status()

    def status(self, db: Optional[Session] = None) -> SimulatorStatusResponse:
        own = db is None
        session = db or SessionLocal()
        active_count = 0
        try:
            active_count = session.query(Asset).filter(Asset.operational_status != "Offline").count()
        except Exception as exc:
            logger.warning("Failed to query active asset count for simulator status: %s", exc)
        finally:
            if own:
                session.close()

        with self._lock:
            return SimulatorStatusResponse(
                running=self._running,
                interval_seconds=self._interval_seconds,
                cycles_completed=self._cycles_completed,
                last_run_at=self._last_run_at,
                last_readings_generated=self._last_readings_generated,
                active_assets_count=active_count,
                last_error=self._last_error,
                consecutive_errors=self._consecutive_errors,
            )


simulator_manager = SensorSimulatorManager()
