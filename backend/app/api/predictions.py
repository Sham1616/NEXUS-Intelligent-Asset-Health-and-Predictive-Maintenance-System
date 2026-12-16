from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.database.session import get_db
from app.ml.predictor import ml_predictor
from app.models.prediction import Prediction
from app.models.user import User
from app.schemas.prediction import PredictionResponse
from app.services.prediction_service import (
    get_latest_prediction_for_asset,
    list_all_latest_predictions,
    run_prediction_for_asset,
)

router = APIRouter(prefix="/predictions", tags=["Predictions"])


@router.get("", response_model=List[PredictionResponse])
def get_predictions(
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> List[PredictionResponse]:
    return list_all_latest_predictions(db)


@router.get("/model-metrics")
def get_model_metrics(
    current_user: User = Depends(get_current_user),
) -> dict:
    return ml_predictor.get_metrics()


@router.get("/{asset_id}", response_model=PredictionResponse)
def get_asset_prediction(
    asset_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PredictionResponse:
    return get_latest_prediction_for_asset(db, asset_id)


@router.post("/{asset_id}/run", response_model=PredictionResponse)
def trigger_asset_prediction(
    asset_id: int,
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> PredictionResponse:
    return run_prediction_for_asset(db, asset_id, raise_if_missing_model=True)


@router.get("/{asset_id}/history", response_model=List[dict])
def get_asset_prediction_history(
    asset_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[dict]:
    rows = (
        db.query(Prediction)
        .filter(Prediction.asset_id == asset_id)
        .order_by(Prediction.predicted_at.asc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": r.id,
            "health_score": r.health_score,
            "failure_probability": r.failure_probability,
            "predicted_rul_days": r.predicted_rul_days,
            "health_status": r.health_status,
            "predicted_at": r.predicted_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/{asset_id}/explanation", response_model=dict)
def get_asset_prediction_explanation(
    asset_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    pred = get_latest_prediction_for_asset(db, asset_id)
    return {
        "asset_id": pred.asset_id,
        "asset_code": pred.asset_code,
        "status": pred.status,
        "explanation_method": pred.explanation_method,
        "contributing_factors": [f.model_dump() for f in pred.contributing_factors],
        "recommendation_text": pred.recommendation_text,
        "recommendation_source": pred.recommendation_source,
    }
