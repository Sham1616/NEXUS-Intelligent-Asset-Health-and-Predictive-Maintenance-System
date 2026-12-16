# NEXUS Machine Learning Methodology

## 1. Training Dataset & Limitations

Because real-world labeled failure telemetry across all five industrial asset classes (`Pump`, `Chiller`, `Generator`, `AHU`, `Elevator`) is proprietary, `app/ml/data_generator.py` synthesizes a reproducible **7,500-sample** dataset (`random_state=42`) modeling four operating regimes:
- **Healthy (46%)**: values centered inside asset-specific normal ranges with near-zero drift.
- **Early Degrading (22%)**: moderate excursions toward warning bounds and positive trend slopes.
- **Degrading (18%)**: sustained above-warning vibration/temperature/power and abnormal pressure.
- **Critical (14%)**: severe multi-sensor deviations beyond critical limits.

> **Limitation**: Evaluation metrics reflect held-out synthetic test performance and do **not** guarantee real-world industrial accuracy without retraining on plant-specific historical failure logs.

## 2. Feature Engineering (`app/ml/features.py`)

A raw reading of `70 °C` is normal for a Generator but critical for a Chiller. Therefore, the pipeline builds **15 engineered features** combining:
- `asset_type_idx` and raw sensor values (`temperature`, `vibration`, `pressure`, `power_consumption`, `runtime_hours`)
- Asset-normalized positive deviations (`temp_deviation`, `vib_deviation`, `press_deviation`, `power_deviation`) computed relative to each asset type's configured normal and critical bounds
- Short-window trend slopes (`temp_trend`, `vib_trend`, `press_trend`, `power_trend`)
- `combined_stress_index`: weighted composite stress metric

## 3. Models & Observed Evaluation Metrics

Trained via `python -m app.ml.train` with an 80/20 stratified split (6,000 train / 1,500 test):

### Model 1: Failure Prediction (`GradientBoostingClassifier` vs `RandomForestClassifier`)
Trained on 6,000 samples (400 asset episodes) and evaluated on 1,500 samples (100 held-out asset episodes) via `GroupShuffleSplit`:
- **GradientBoostingClassifier (Selected)**: Accuracy `0.9007`, Precision `0.4545`, Recall `0.1379`, F1-score `0.2116`, ROC-AUC `0.6520`, Confusion Matrix `[[1331, 24], [125, 20]]`
- **RandomForestClassifier**: Accuracy `0.8953`, Precision `0.4118`, Recall `0.1931`, F1-score `0.2629`, ROC-AUC `0.6341`, Confusion Matrix `[[1315, 40], [117, 28]]`

### Model 2: Asset Health Score (Deterministic 0–100)
Computed deterministically in `app/ml/health_score.py` from weighted sensor deviations (vibration, temperature, pressure, power), sustained upward trend penalties, and ML failure probability penalty:
- **80–100**: `Good`
- **50–79**: `Watch`
- **0–49**: `Critical`

### Model 3: Remaining Useful Life (`RandomForestRegressor`)
Estimates RUL in days (`1–365`), accompanied by an explicit disclaimer that it is a statistical estimate based on training patterns rather than a guaranteed failure date:
- **MAE**: `6.24 days`
- **RMSE**: `7.73 days`
- **R² Score**: `0.9906`

## 4. Explainability & Cold-Start Handling

- **SHAP TreeExplainer**: Computes per-feature positive-class Shapley contributions (`explanation_method="shap"`) and maps the top drivers to domain-readable statements.
- **Fallback**: If SHAP is unavailable or fails on an environment, `explainer.py` falls back to normalized deviation × Random Forest feature importance (`explanation_method="feature_deviation"`) and reports the method honestly.
- **Cold-Start Guard**: Assets with fewer than 3 readings or fewer than 3 distinct core sensors receive `status="insufficient_data"` and `null` scores—never fabricated probabilities.
