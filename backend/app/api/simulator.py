from typing import Optional
from fastapi import APIRouter, Body, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.database.session import get_db
from app.models.user import User
from app.schemas.dashboard import SimulatorStartRequest, SimulatorStatusResponse
from app.simulator.engine import simulator_manager

router = APIRouter(prefix="/simulator", tags=["Simulator"])


@router.get("/status", response_model=SimulatorStatusResponse)
def get_simulator_status(
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> SimulatorStatusResponse:
    return simulator_manager.status(db)


@router.post("/start", response_model=SimulatorStatusResponse)
def start_simulator(
    payload: Optional[SimulatorStartRequest] = Body(default=None),
    current_user: User = Depends(require_roles("admin")),
) -> SimulatorStatusResponse:
    interval = payload.interval_seconds if payload else 15
    asset_ids = payload.asset_ids if payload else None
    return simulator_manager.start(interval_seconds=interval, asset_ids=asset_ids)


@router.post("/stop", response_model=SimulatorStatusResponse)
def stop_simulator(
    current_user: User = Depends(require_roles("admin")),
) -> SimulatorStatusResponse:
    return simulator_manager.stop()


@router.post("/run-once", response_model=dict)
def run_simulator_once(
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> dict:
    count = simulator_manager.run_once(db=db)
    return {
        "message": f"Simulation cycle completed. Generated {count} sensor readings and updated predictions.",
        "readings_generated": count,
        "status": simulator_manager.status(db).model_dump(),
    }
