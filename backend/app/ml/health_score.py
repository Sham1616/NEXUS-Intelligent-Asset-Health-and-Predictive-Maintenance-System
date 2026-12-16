from typing import Dict, Tuple

from app.ml.features import DEFAULT_SENSOR_SPECS, compute_sensor_deviation


def classify_health_status(health_score: float) -> str:
    """
    Deterministic health score classification:
    - 80–100: Good
    - 50–79: Watch
    - 0–49: Critical
    """
    if health_score >= 80.0:
        return "Good"
    if health_score >= 50.0:
        return "Watch"
    return "Critical"


def classify_failure_risk(failure_probability: float) -> str:
    if failure_probability >= 0.75:
        return "Critical"
    if failure_probability >= 0.50:
        return "High"
    if failure_probability >= 0.25:
        return "Medium"
    return "Low"


def calculate_health_score(
    asset_type: str,
    latest_values: Dict[str, float],
    trends: Dict[str, float],
    failure_probability: float,
    specs: Dict[str, Tuple[float, float, float, float]] | None = None,
) -> float:
    """
    Deterministic 0-100 Asset Health Score formula.

    Combines:
    1. Weighted normalized deviations from asset-specific operating ranges
       (vibration 30 pts, temperature 25 pts, pressure 15 pts, power 12 pts).
    2. Sustained upward sensor trend penalties (up to 10 pts).
    3. ML failure probability risk alignment (up to 25 pts).

    Returns a float clamped to [0.0, 100.0].
    """
    type_specs = DEFAULT_SENSOR_SPECS.get(asset_type, DEFAULT_SENSOR_SPECS["Pump"])

    def bounds(sensor: str) -> Tuple[float, float, float, float]:
        if specs and sensor in specs:
            return specs[sensor]
        _, _, _, n_min, n_max, w_max, c_max = type_specs[sensor]
        return (n_min, n_max, w_max, c_max)

    penalty = 0.0

    if "vibration" in latest_values:
        b = bounds("vibration")
        v_dev = compute_sensor_deviation(latest_values["vibration"], b[0], b[1], b[3], allow_low_anomaly=False)
        penalty += min(32.0, v_dev * 24.0)

    if "temperature" in latest_values:
        b = bounds("temperature")
        t_dev = compute_sensor_deviation(latest_values["temperature"], b[0], b[1], b[3], allow_low_anomaly=False)
        penalty += min(28.0, t_dev * 21.0)

    if "pressure" in latest_values:
        b = bounds("pressure")
        p_dev = compute_sensor_deviation(latest_values["pressure"], b[0], b[1], b[3], allow_low_anomaly=True)
        penalty += min(18.0, p_dev * 14.0)

    if "power_consumption" in latest_values:
        b = bounds("power_consumption")
        pw_dev = compute_sensor_deviation(latest_values["power_consumption"], b[0], b[1], b[3], allow_low_anomaly=False)
        penalty += min(14.0, pw_dev * 11.0)

    # Trend penalty for sustained deterioration
    vib_trend = max(0.0, float(trends.get("vibration", 0.0)))
    temp_trend = max(0.0, float(trends.get("temperature", 0.0)))
    power_trend = max(0.0, float(trends.get("power_consumption", 0.0)))
    trend_penalty = min(12.0, vib_trend * 5.0 + temp_trend * 2.5 + power_trend * 1.5)
    penalty += trend_penalty

    # ML failure probability penalty
    ml_penalty = max(0.0, min(1.0, failure_probability)) * 28.0
    penalty += ml_penalty

    score = max(0.0, min(100.0, 100.0 - penalty))
    return round(score, 1)
