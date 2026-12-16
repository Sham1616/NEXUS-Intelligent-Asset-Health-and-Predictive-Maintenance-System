import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import pandas as pd

from app.core.config import get_settings
from app.core.exceptions import NexusError
from app.ml.explainer import explain_prediction
from app.ml.features import FEATURE_NAMES, build_feature_vector
from app.ml.health_score import (
    calculate_health_score,
    classify_failure_risk,
    classify_health_status,
)


class ModelUnavailableError(NexusError):
    def __init__(self, message: str = "Trained ML model bundle is not available") -> None:
        super().__init__(message, status_code=503, error_code="ML_MODEL_UNAVAILABLE")


class MLPredictorService:
    """Loads persisted Random Forest models and produces failure, health, RUL, and explanations."""

    def __init__(self) -> None:
        self._bundle: Optional[Dict[str, Any]] = None
        self._loaded_path: Optional[Path] = None

    def _resolve_path(self, raw_path: str) -> Path:
        p = Path(raw_path)
        if p.is_absolute():
            return p
        backend_root = Path(__file__).resolve().parents[2]
        return backend_root / p

    def load_bundle(self, force_reload: bool = False) -> Dict[str, Any]:
        settings = get_settings()
        model_path = self._resolve_path(settings.MODEL_PATH)
        if self._bundle is not None and not force_reload and self._loaded_path == model_path:
            return self._bundle

        if not model_path.exists():
            raise ModelUnavailableError(
                f"ML model file not found at '{model_path}'. Run 'python -m app.ml.train' to train models."
            )

        try:
            bundle = joblib.load(model_path)
            if "classifier" not in bundle or "regressor" not in bundle:
                raise ModelUnavailableError("ML model bundle is corrupted or missing required estimators.")
            self._bundle = bundle
            self._loaded_path = model_path
            return bundle
        except ModelUnavailableError:
            raise
        except Exception as exc:
            raise ModelUnavailableError(f"Failed to load ML model bundle: {exc}") from exc

    def get_metrics(self) -> Dict[str, Any]:
        settings = get_settings()
        metrics_path = self._resolve_path(settings.METRICS_PATH)
        if metrics_path.exists():
            return json.loads(metrics_path.read_text(encoding="utf-8"))
        bundle = self.load_bundle()
        return bundle.get("metrics", {})

    def predict(
        self,
        asset_type: str,
        latest_values: Dict[str, float],
        trends: Dict[str, float],
        specs: Optional[Dict[str, Tuple[float, float, float, float]]] = None,
    ) -> Dict[str, Any]:
        bundle = self.load_bundle()
        classifier = bundle["classifier"]
        regressor = bundle["regressor"]
        model_version = bundle.get("model_version", "nexus-rf-v1.0.0")

        feature_row = build_feature_vector(asset_type, latest_values, trends, specs)
        X_df = pd.DataFrame([feature_row], columns=FEATURE_NAMES)

        try:
            prob = float(classifier.predict_proba(X_df)[0][1])
            rul_days = float(regressor.predict(X_df)[0])
        except Exception as exc:
            raise NexusError(
                f"ML prediction inference failed: {exc}",
                status_code=500,
                error_code="ML_INFERENCE_ERROR",
            ) from exc

        prob = round(max(0.0, min(1.0, prob)), 4)
        rul_days = round(max(1.0, min(365.0, rul_days)), 1)

        health_score = calculate_health_score(asset_type, latest_values, trends, prob, specs)
        health_status = classify_health_status(health_score)
        risk_label = classify_failure_risk(prob)

        explanation_method, contributing_factors = explain_prediction(
            classifier=classifier,
            feature_row=feature_row,
            asset_type=asset_type,
            latest_values=latest_values,
            trends=trends,
            specs=specs,
        )

        return {
            "health_score": health_score,
            "health_status": health_status,
            "failure_probability": prob,
            "failure_risk_label": risk_label,
            "predicted_rul_days": rul_days,
            "model_version": model_version,
            "explanation_method": explanation_method,
            "contributing_factors": contributing_factors,
        }


ml_predictor = MLPredictorService()
