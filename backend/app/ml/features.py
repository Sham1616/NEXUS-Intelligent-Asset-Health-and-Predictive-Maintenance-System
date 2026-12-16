from typing import Dict, List, Tuple

ASSET_TYPES: List[str] = ["Pump", "Chiller", "Generator", "AHU", "Elevator"]
ASSET_TYPE_INDEX: Dict[str, int] = {name: idx for idx, name in enumerate(ASSET_TYPES)}

CORE_SENSORS: List[str] = ["temperature", "vibration", "pressure", "power_consumption"]
ALL_SENSORS: List[str] = CORE_SENSORS + ["runtime_hours"]

SENSOR_UNITS: Dict[str, str] = {
    "temperature": "°C",
    "vibration": "mm/s",
    "pressure": "bar",
    "power_consumption": "kW",
    "runtime_hours": "hrs",
}

# Asset-specific physical operating limits and normal/warning/critical thresholds.
# Each entry: (unit, min_valid, max_valid, normal_min, normal_max, warning_max, critical_max)
DEFAULT_SENSOR_SPECS: Dict[str, Dict[str, Tuple[str, float, float, float, float, float, float]]] = {
    "Pump": {
        "temperature": ("°C", 0.0, 180.0, 35.0, 72.0, 85.0, 95.0),
        "vibration": ("mm/s", 0.0, 50.0, 0.4, 4.2, 6.5, 8.5),
        "pressure": ("bar", 0.0, 40.0, 3.5, 9.0, 11.5, 13.5),
        "power_consumption": ("kW", 0.0, 250.0, 12.0, 32.0, 40.0, 48.0),
        "runtime_hours": ("hrs", 0.0, 250000.0, 0.0, 30000.0, 45000.0, 60000.0),
    },
    "Chiller": {
        "temperature": ("°C", 1.0, 95.0, 5.0, 16.0, 22.0, 28.0),
        "vibration": ("mm/s", 0.0, 40.0, 0.3, 3.5, 5.5, 7.5),
        "pressure": ("bar", 0.0, 35.0, 4.0, 12.0, 15.0, 18.0),
        "power_consumption": ("kW", 0.0, 600.0, 45.0, 130.0, 165.0, 195.0),
        "runtime_hours": ("hrs", 0.0, 250000.0, 0.0, 35000.0, 50000.0, 65000.0),
    },
    "Generator": {
        "temperature": ("°C", -10.0, 200.0, 65.0, 95.0, 108.0, 118.0),
        "vibration": ("mm/s", 0.0, 60.0, 0.8, 5.5, 8.5, 11.0),
        "pressure": ("bar", 0.0, 25.0, 3.0, 6.5, 8.0, 9.5),
        "power_consumption": ("kW", 0.0, 1500.0, 80.0, 320.0, 400.0, 460.0),
        "runtime_hours": ("hrs", 0.0, 250000.0, 0.0, 25000.0, 40000.0, 55000.0),
    },
    "AHU": {
        "temperature": ("°C", -15.0, 85.0, 16.0, 28.0, 35.0, 42.0),
        "vibration": ("mm/s", 0.0, 35.0, 0.3, 3.0, 5.0, 7.0),
        "pressure": ("bar", 0.0, 10.0, 0.5, 2.5, 3.5, 4.5),
        "power_consumption": ("kW", 0.0, 150.0, 8.0, 25.0, 33.0, 40.0),
        "runtime_hours": ("hrs", 0.0, 250000.0, 0.0, 40000.0, 55000.0, 70000.0),
    },
    "Elevator": {
        "temperature": ("°C", 0.0, 110.0, 25.0, 55.0, 68.0, 80.0),
        "vibration": ("mm/s", 0.0, 30.0, 0.2, 2.5, 4.2, 6.0),
        "pressure": ("bar", 0.0, 60.0, 10.0, 24.0, 30.0, 36.0),
        "power_consumption": ("kW", 0.0, 120.0, 10.0, 28.0, 36.0, 44.0),
        "runtime_hours": ("hrs", 0.0, 250000.0, 0.0, 35000.0, 50000.0, 65000.0),
    },
}

FEATURE_NAMES: List[str] = [
    "asset_type_idx",
    "temperature",
    "vibration",
    "pressure",
    "power_consumption",
    "runtime_hours",
    "temp_deviation",
    "vib_deviation",
    "press_deviation",
    "power_deviation",
    "temp_trend",
    "vib_trend",
    "press_trend",
    "power_trend",
    "combined_stress_index",
]


def compute_sensor_deviation(
    value: float,
    normal_min: float,
    normal_max: float,
    critical_max: float,
    allow_low_anomaly: bool = False,
) -> float:
    """
    Compute normalized positive deviation outside normal operating bounds.
    0.0 = inside normal range; ~1.0 = at critical threshold; >1.0 = beyond critical.
    """
    span = max(critical_max - normal_max, 1e-3)
    if value > normal_max:
        return round((value - normal_max) / span, 4)
    if allow_low_anomaly and value < normal_min:
        low_span = max(normal_min * 0.5, 1e-3)
        return round((normal_min - value) / low_span, 4)
    return 0.0


def build_feature_vector(
    asset_type: str,
    latest_values: Dict[str, float],
    trends: Dict[str, float],
    specs: Dict[str, Tuple[float, float, float, float]] | None = None,
) -> List[float]:
    """
    Build ordered feature vector for ML classifier and RUL regressor.
    `specs` maps sensor_type -> (normal_min, normal_max, warning_max, critical_max).
    """
    type_specs = DEFAULT_SENSOR_SPECS.get(asset_type, DEFAULT_SENSOR_SPECS["Pump"])

    def get_bounds(sensor: str) -> Tuple[float, float, float, float]:
        if specs and sensor in specs:
            return specs[sensor]
        _, _, _, n_min, n_max, w_max, c_max = type_specs[sensor]
        return (n_min, n_max, w_max, c_max)

    t_val = float(latest_values.get("temperature", get_bounds("temperature")[1] * 0.8))
    v_val = float(latest_values.get("vibration", get_bounds("vibration")[1] * 0.6))
    p_val = float(latest_values.get("pressure", (get_bounds("pressure")[0] + get_bounds("pressure")[1]) / 2.0))
    pw_val = float(latest_values.get("power_consumption", get_bounds("power_consumption")[1] * 0.75))
    rt_val = float(latest_values.get("runtime_hours", 5000.0))

    t_bounds = get_bounds("temperature")
    v_bounds = get_bounds("vibration")
    p_bounds = get_bounds("pressure")
    pw_bounds = get_bounds("power_consumption")

    temp_dev = compute_sensor_deviation(t_val, t_bounds[0], t_bounds[1], t_bounds[3], allow_low_anomaly=False)
    vib_dev = compute_sensor_deviation(v_val, v_bounds[0], v_bounds[1], v_bounds[3], allow_low_anomaly=False)
    press_dev = compute_sensor_deviation(p_val, p_bounds[0], p_bounds[1], p_bounds[3], allow_low_anomaly=True)
    power_dev = compute_sensor_deviation(pw_val, pw_bounds[0], pw_bounds[1], pw_bounds[3], allow_low_anomaly=False)

    t_trend = float(trends.get("temperature", 0.0))
    v_trend = float(trends.get("vibration", 0.0))
    p_trend = float(trends.get("pressure", 0.0))
    pw_trend = float(trends.get("power_consumption", 0.0))

    combined_stress = round(
        0.35 * vib_dev
        + 0.30 * temp_dev
        + 0.18 * press_dev
        + 0.17 * power_dev
        + 0.10 * max(0.0, v_trend)
        + 0.05 * max(0.0, t_trend),
        4,
    )

    return [
        float(ASSET_TYPE_INDEX.get(asset_type, 0)),
        round(t_val, 3),
        round(v_val, 3),
        round(p_val, 3),
        round(pw_val, 3),
        round(rt_val, 2),
        temp_dev,
        vib_dev,
        press_dev,
        power_dev,
        round(t_trend, 4),
        round(v_trend, 4),
        round(p_trend, 4),
        round(pw_trend, 4),
        combined_stress,
    ]
