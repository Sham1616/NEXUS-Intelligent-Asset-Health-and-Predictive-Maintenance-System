from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from app.ml.features import DEFAULT_SENSOR_SPECS, FEATURE_NAMES

FEATURE_TO_SENSOR = {
    "temperature": "temperature",
    "temp_deviation": "temperature",
    "temp_trend": "temperature",
    "vibration": "vibration",
    "vib_deviation": "vibration",
    "vib_trend": "vibration",
    "pressure": "pressure",
    "press_deviation": "pressure",
    "press_trend": "pressure",
    "power_consumption": "power_consumption",
    "power_deviation": "power_consumption",
    "power_trend": "power_consumption",
    "runtime_hours": "runtime_hours",
}


def _describe_factor(
    feature: str,
    impact: float,
    asset_type: str,
    latest_values: Dict[str, float],
    trends: Dict[str, float],
    specs: Optional[Dict[str, Tuple[float, float, float, float]]] = None,
) -> Dict[str, Any]:
    type_specs = DEFAULT_SENSOR_SPECS.get(asset_type, DEFAULT_SENSOR_SPECS["Pump"])
    sensor = FEATURE_TO_SENSOR.get(feature)
    direction = "risk_increasing" if impact >= 0 else "healthy_indicator"

    current_val = latest_values.get(sensor) if sensor else None
    normal_range_str = None
    unit = ""

    if sensor and sensor in type_specs:
        unit = type_specs[sensor][0]
        if specs and sensor in specs:
            n_min, n_max, w_max, c_max = specs[sensor]
        else:
            _, _, _, n_min, n_max, w_max, c_max = type_specs[sensor]
        normal_range_str = f"{n_min}–{n_max} {unit}"

        if feature.endswith("_trend"):
            t_val = trends.get(sensor, 0.0)
            if t_val > 0.15:
                desc = f"{sensor.replace('_', ' ').title()} showing a sustained upward trend (+{t_val:.2f} {unit}/step)."
            elif t_val < -0.15:
                desc = f"{sensor.replace('_', ' ').title()} showing a downward shift ({t_val:.2f} {unit}/step)."
            else:
                desc = f"{sensor.replace('_', ' ').title()} trend remains relatively steady."
        elif current_val is not None:
            if sensor == "runtime_hours":
                desc = f"Cumulative runtime at {current_val:,.0f} hrs influencing mechanical wear profile."
            elif current_val > c_max:
                desc = (
                    f"{sensor.replace('_', ' ').title()} critically above normal operating range "
                    f"({current_val:.2f} {unit} vs normal {normal_range_str})."
                )
            elif current_val > w_max:
                desc = (
                    f"{sensor.replace('_', ' ').title()} significantly above normal operating range "
                    f"({current_val:.2f} {unit} vs normal {normal_range_str})."
                )
            elif current_val > n_max:
                desc = (
                    f"{sensor.replace('_', ' ').title()} moderately elevated above baseline "
                    f"({current_val:.2f} {unit} vs normal {normal_range_str})."
                )
            elif sensor == "pressure" and current_val < n_min:
                desc = (
                    f"Pressure below normal operating range "
                    f"({current_val:.2f} {unit} vs normal {normal_range_str})."
                )
            else:
                desc = (
                    f"{sensor.replace('_', ' ').title()} within normal operating range "
                    f"({current_val:.2f} {unit}, normal {normal_range_str})."
                )
        else:
            desc = f"{feature.replace('_', ' ').title()} contributed to model risk assessment."
    elif feature == "combined_stress_index":
        desc = "Combined multi-sensor stress index reflecting simultaneous deviations across core sensors."
    else:
        desc = f"{feature.replace('_', ' ').title()} contribution to failure prediction."

    return {
        "feature": feature,
        "sensor_type": sensor,
        "impact": round(float(impact), 4),
        "direction": direction,
        "description": desc,
        "current_value": round(float(current_val), 3) if current_val is not None else None,
        "normal_range": normal_range_str,
    }


def explain_prediction(
    classifier: Any,
    feature_row: List[float],
    asset_type: str,
    latest_values: Dict[str, float],
    trends: Dict[str, float],
    specs: Optional[Dict[str, Tuple[float, float, float, float]]] = None,
    top_k: int = 4,
) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Generate prediction explanations using SHAP TreeExplainer where compatible,
    with a deterministic feature-deviation fallback when SHAP is unavailable or fails.
    Always accurately reports which explanation method was used.
    """
    X_df = pd.DataFrame([feature_row], columns=FEATURE_NAMES)
    impacts: Optional[np.ndarray] = None
    method = "feature_deviation"

    try:
        import shap  # type: ignore

        explainer = shap.TreeExplainer(classifier)
        shap_vals = explainer.shap_values(X_df)

        # Handle SHAP versions returning list[array] vs 3D ndarray (samples, features, classes)
        if isinstance(shap_vals, list):
            class_one_vals = np.asarray(shap_vals[1] if len(shap_vals) > 1 else shap_vals[0])
            impacts = class_one_vals[0]
        else:
            arr = np.asarray(shap_vals)
            if arr.ndim == 3:
                impacts = arr[0, :, 1] if arr.shape[2] > 1 else arr[0, :, 0]
            elif arr.ndim == 2:
                impacts = arr[0]

        if impacts is not None and len(impacts) == len(FEATURE_NAMES) and np.all(np.isfinite(impacts)):
            method = "shap"
        else:
            impacts = None
    except Exception:
        impacts = None
        method = "feature_deviation"

    if impacts is None:
        # Reliable deterministic deviation * model feature importance fallback
        importances = getattr(classifier, "feature_importances_", np.ones(len(FEATURE_NAMES)) / len(FEATURE_NAMES))
        row_arr = np.asarray(feature_row, dtype=float)
        # Focus on deviation, trend, and stress features (indices 6..14) plus runtime
        weights = np.zeros(len(FEATURE_NAMES), dtype=float)
        for idx, fname in enumerate(FEATURE_NAMES):
            if fname.endswith("_deviation") or fname == "combined_stress_index":
                weights[idx] = row_arr[idx] * float(importances[idx]) * 2.0
            elif fname.endswith("_trend"):
                weights[idx] = max(0.0, row_arr[idx]) * float(importances[idx]) * 0.8
            elif fname == "runtime_hours":
                weights[idx] = (row_arr[idx] / 50000.0) * float(importances[idx])
            else:
                weights[idx] = 0.01 * float(importances[idx])
        impacts = weights

    # Rank features by positive risk-increasing impact first, else highest absolute impact
    indexed = list(zip(FEATURE_NAMES, impacts))
    # Deduplicate by sensor_type so we show distinct actionable factors
    ranked = sorted(indexed, key=lambda x: (x[1] > 0, abs(x[1])), reverse=True)

    factors: List[Dict[str, Any]] = []
    seen_sensors = set()
    for fname, imp in ranked:
        if fname == "asset_type_idx":
            continue
        sensor = FEATURE_TO_SENSOR.get(fname, fname)
        if sensor in seen_sensors and fname != "combined_stress_index":
            continue
        factors.append(
            _describe_factor(fname, float(imp), asset_type, latest_values, trends, specs)
        )
        seen_sensors.add(sensor)
        if len(factors) >= top_k:
            break

    return method, factors
