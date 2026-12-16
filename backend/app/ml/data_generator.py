import numpy as np
import pandas as pd

from app.ml.features import ASSET_TYPES, DEFAULT_SENSOR_SPECS, FEATURE_NAMES, build_feature_vector


def generate_synthetic_dataset(n_samples: int = 7500, random_state: int = 42) -> pd.DataFrame:
    """
    Generate correlated time-series telemetry trajectories for individual simulated
    asset episodes across all 5 asset types.

    Each episode simulates a distinct asset over sequential time steps with progressive
    degradation, autocorrelated sensor drift, and rolling trend calculation.
    Splitting by `asset_episode_id` prevents temporal/asset data leakage.

    Note: Dataset is synthetic; evaluation metrics do not guarantee real-world
    industrial accuracy without site-specific calibration.
    """
    rng = np.random.default_rng(random_state)
    steps_per_episode = 15
    n_episodes = max(1, n_samples // steps_per_episode)
    rows = []

    trajectories = ["healthy_run", "gradual_degradation", "accelerated_failure"]
    traj_weights = [0.45, 0.35, 0.20]

    for ep_id in range(n_episodes):
        asset_type = ASSET_TYPES[int(rng.integers(0, len(ASSET_TYPES)))]
        specs = DEFAULT_SENSOR_SPECS[asset_type]
        traj = rng.choice(trajectories, p=traj_weights)

        _, _, _, t_min, t_max, t_warn, t_crit = specs["temperature"]
        _, _, _, v_min, v_max, v_warn, v_crit = specs["vibration"]
        _, _, _, p_min, p_max, p_warn, p_crit = specs["pressure"]
        _, _, _, pw_min, pw_max, pw_warn, pw_crit = specs["power_consumption"]

        # Initialize episode starting state inside normal operating bounds
        temp = float(rng.uniform(t_min + 0.2 * (t_max - t_min), t_max * 0.88))
        vib = float(rng.uniform(v_min + 0.15 * (v_max - v_min), v_max * 0.80))
        press = float(rng.uniform(p_min + 0.2 * (p_max - p_min), p_max * 0.88))
        power = float(rng.uniform(pw_min + 0.2 * (pw_max - pw_min), pw_max * 0.88))
        runtime = float(rng.uniform(500.0, 22000.0))

        history_t, history_v, history_p, history_pw = [temp], [vib], [press], [power]

        # Degradation onset step for degrading/failure trajectories
        onset_step = int(rng.integers(2, 6)) if traj != "healthy_run" else steps_per_episode + 1
        press_drop_mode = rng.random() < 0.35

        for step in range(steps_per_episode):
            if step < onset_step:
                # Healthy progression with small autocorrelated fluctuations
                temp += float(rng.normal(0.0, (t_max - t_min) * 0.02))
                vib += float(rng.normal(0.0, (v_max - v_min) * 0.03))
                press += float(rng.normal(0.0, (p_max - p_min) * 0.02))
                power += float(rng.normal(0.0, (pw_max - pw_min) * 0.02))
                severity = 0.08
            else:
                progress = (step - onset_step + 1) / max(1, (steps_per_episode - onset_step))
                rate = 1.0 if traj == "gradual_degradation" else 1.55

                temp += float(rng.uniform(0.3, 1.4) * rate * (t_crit - t_max) / 10.0 + rng.normal(0, 0.3))
                vib += float(rng.uniform(0.25, 0.9) * rate * (v_crit - v_max) / 10.0 + rng.normal(0, 0.1))
                if press_drop_mode:
                    press -= float(rng.uniform(0.15, 0.6) * rate * (p_max - p_min) / 10.0)
                else:
                    press += float(rng.uniform(0.2, 0.8) * rate * (p_crit - p_max) / 10.0)
                power += float(rng.uniform(0.2, 1.1) * rate * (pw_crit - pw_max) / 10.0 + rng.normal(0, 0.3))
                severity = min(1.0, 0.20 + 0.78 * progress * (1.15 if traj == "accelerated_failure" else 0.85))

            runtime += float(rng.uniform(4.0, 12.0))

            history_t.append(temp)
            history_v.append(vib)
            history_p.append(press)
            history_pw.append(power)

            def _slope(arr):
                w = arr[-5:]
                if len(w) < 2:
                    return 0.0
                return float(sum(w[i + 1] - w[i] for i in range(len(w) - 1)) / (len(w) - 1))

            latest = {
                "temperature": temp,
                "vibration": vib,
                "pressure": press,
                "power_consumption": power,
                "runtime_hours": runtime,
            }
            trends = {
                "temperature": _slope(history_t),
                "vibration": _slope(history_v),
                "pressure": _slope(history_p),
                "power_consumption": _slope(history_pw),
            }

            vec = build_feature_vector(asset_type, latest, trends)
            stress = vec[-1]

            risk_logit = -3.0 + 3.6 * stress + 0.55 * (runtime / 50000.0) + rng.normal(0, 0.30)
            failure_prob_true = 1.0 / (1.0 + np.exp(-risk_logit))
            failure_label = int(rng.random() < failure_prob_true)

            base_rul = 340.0 * np.exp(-2.30 * max(0.0, stress)) * (1.0 - 0.20 * min(runtime / 65000.0, 1.0))
            rul_days = float(np.clip(base_rul + rng.normal(0, 7.0) - 20.0 * severity, 1.0, 365.0))

            row = dict(zip(FEATURE_NAMES, vec))
            row["asset_episode_id"] = ep_id
            row["asset_type"] = asset_type
            row["regime"] = traj
            row["failure_label"] = failure_label
            row["rul_days"] = round(rul_days, 1)
            rows.append(row)

    return pd.DataFrame(rows)
