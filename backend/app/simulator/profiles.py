from typing import Dict
import random

from app.ml.features import DEFAULT_SENSOR_SPECS


def generate_progressive_readings(
    asset_type: str,
    profile: str,
    previous_values: Dict[str, float],
    step_index: int,
    rng: random.Random | None = None,
) -> Dict[str, float]:
    """
    Generate physically realistic, gradually progressing telemetry for a single asset
    supporting 8+ operating profiles:
    healthy, degrading, critical, abnormal_temperature, excessive_vibration,
    pressure_anomaly, excessive_power, intermittent_failure, stale_delayed.
    """
    r = rng or random
    specs = DEFAULT_SENSOR_SPECS.get(asset_type, DEFAULT_SENSOR_SPECS["Pump"])

    _, _, _, t_min, t_max, t_warn, t_crit = specs["temperature"]
    _, _, _, v_min, v_max, v_warn, v_crit = specs["vibration"]
    _, _, _, p_min, p_max, p_warn, p_crit = specs["pressure"]
    _, _, _, pw_min, pw_max, pw_warn, pw_crit = specs["power_consumption"]

    prev_t = previous_values.get("temperature", (t_min + t_max) * 0.5)
    prev_v = previous_values.get("vibration", (v_min + v_max) * 0.5)
    prev_p = previous_values.get("pressure", (p_min + p_max) * 0.5)
    prev_pw = previous_values.get("power_consumption", (pw_min + pw_max) * 0.5)
    prev_rt = previous_values.get("runtime_hours", 4200.0)

    # Baseline healthy targets
    t_target = t_min + 0.55 * (t_max - t_min) + r.uniform(-1.0, 1.0)
    v_target = v_min + 0.45 * (v_max - v_min) + r.uniform(-0.15, 0.15)
    p_target = p_min + 0.50 * (p_max - p_min) + r.uniform(-0.2, 0.2)
    pw_target = pw_min + 0.52 * (pw_max - pw_min) + r.uniform(-0.7, 0.7)

    if profile == "degrading":
        drift = min(1.0, 0.25 + step_index * 0.06)
        t_target = t_max + drift * (t_warn - t_max) * 1.15 + r.uniform(-0.6, 1.2)
        v_target = v_max + drift * (v_warn - v_max) * 1.15 + r.uniform(-0.1, 0.3)
        p_target = p_warn + drift * 0.45 * (p_crit - p_warn) + r.uniform(-0.2, 0.3)
        pw_target = pw_max + drift * (pw_warn - pw_max) * 1.1 + r.uniform(-0.4, 1.0)
    elif profile == "critical":
        sev = min(1.15, 0.85 + step_index * 0.04)
        t_target = t_crit * (0.98 + 0.08 * sev) + r.uniform(-0.5, 2.0)
        v_target = v_crit * (0.98 + 0.14 * sev) + r.uniform(-0.1, 0.5)
        p_target = p_crit * (0.98 + 0.07 * sev) + r.uniform(-0.2, 0.4)
        pw_target = pw_crit * (0.98 + 0.08 * sev) + r.uniform(-0.6, 1.8)
    elif profile == "abnormal_temperature":
        drift = min(1.2, 0.4 + step_index * 0.08)
        t_target = t_warn + drift * (t_crit - t_warn) + r.uniform(0.0, 1.5)
    elif profile == "excessive_vibration":
        drift = min(1.2, 0.4 + step_index * 0.08)
        v_target = v_warn + drift * (v_crit - v_warn) + r.uniform(0.1, 0.6)
    elif profile == "pressure_anomaly":
        p_target = p_min * 0.45 if step_index % 2 == 0 else p_crit * 1.08
    elif profile == "excessive_power":
        drift = min(1.2, 0.4 + step_index * 0.08)
        pw_target = pw_warn + drift * (pw_crit - pw_warn) + r.uniform(0.5, 2.0)
    elif profile == "intermittent_failure":
        if step_index % 3 == 0:
            v_target = v_crit * 1.15
            t_target = t_crit * 1.05

    temp = 0.65 * prev_t + 0.35 * t_target
    vib = 0.65 * prev_v + 0.35 * v_target
    press = 0.65 * prev_p + 0.35 * p_target
    power = 0.65 * prev_pw + 0.35 * pw_target

    _, t_min_v, t_max_v, *_ = specs["temperature"]
    _, v_min_v, v_max_v, *_ = specs["vibration"]
    _, p_min_v, p_max_v, *_ = specs["pressure"]
    _, pw_min_v, pw_max_v, *_ = specs["power_consumption"]

    return {
        "temperature": round(max(t_min_v + 0.5, min(t_max_v - 1.0, temp)), 2),
        "vibration": round(max(v_min_v + 0.05, min(v_max_v - 0.5, vib)), 2),
        "pressure": round(max(p_min_v + 0.1, min(p_max_v - 0.5, press)), 2),
        "power_consumption": round(max(pw_min_v + 0.5, min(pw_max_v - 1.0, power)), 2),
        "runtime_hours": round(prev_rt + r.uniform(0.2, 0.8), 2),
    }
