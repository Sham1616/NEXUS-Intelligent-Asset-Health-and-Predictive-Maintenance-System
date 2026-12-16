from datetime import datetime, timezone
from fastapi.testclient import TestClient

from app.ml.health_score import calculate_health_score, classify_health_status
from app.ml.predictor import ml_predictor
from tests.conftest import auth_headers


def test_health_score_boundaries():
    assert classify_health_status(85.0) == "Good"
    assert classify_health_status(80.0) == "Good"
    assert classify_health_status(79.9) == "Watch"
    assert classify_health_status(50.0) == "Watch"
    assert classify_health_status(49.9) == "Critical"
    assert classify_health_status(0.0) == "Critical"

    healthy_score = calculate_health_score(
        "Pump",
        {"temperature": 55.0, "vibration": 1.8, "pressure": 6.0, "power_consumption": 20.0},
        {"temperature": 0.0, "vibration": 0.0, "pressure": 0.0, "power_consumption": 0.0},
        failure_probability=0.05,
    )
    critical_score = calculate_health_score(
        "Pump",
        {"temperature": 105.0, "vibration": 10.5, "pressure": 15.0, "power_consumption": 55.0},
        {"temperature": 1.2, "vibration": 1.0, "pressure": 0.3, "power_consumption": 1.1},
        failure_probability=0.92,
    )
    assert healthy_score >= 80.0
    assert critical_score < 50.0


def test_new_asset_insufficient_history_does_not_invent_prediction(client: TestClient, test_users):
    admin_hdrs = auth_headers(test_users["admin"])
    res = client.post(
        "/api/assets",
        headers=admin_hdrs,
        json={
            "asset_code": "ELEV-401",
            "name": "New Elevator",
            "asset_type": "Elevator",
            "location": "Core 1",
            "building": "Tower A",
            "manufacturer": "Otis",
            "model_number": "Sky-1",
            "serial_number": "SN-E401",
            "installation_date": "2026-01-01",
        },
    )
    assert res.status_code == 201
    asset_id = res.json()["id"]

    pred = client.get(f"/api/predictions/{asset_id}", headers=admin_hdrs)
    assert pred.status_code == 200
    body = pred.json()
    assert body["status"] == "insufficient_data"
    assert body["health_score"] is None
    assert body["failure_probability"] is None
    assert body["predicted_rul_days"] is None


def test_ml_prediction_explanation_and_fallback_recommendation(client: TestClient, test_users):
    ml_predictor.load_bundle()
    admin_hdrs = auth_headers(test_users["admin"])
    asset_res = client.post(
        "/api/assets",
        headers=admin_hdrs,
        json={
            "asset_code": "PUMP-402",
            "name": "Critical Test Pump",
            "asset_type": "Pump",
            "location": "Bay 3",
            "building": "Plant",
            "manufacturer": "Grundfos",
            "model_number": "CR-95",
            "serial_number": "SN-P402",
            "installation_date": "2022-01-01",
        },
    )
    asset_id = asset_res.json()["id"]
    now = datetime.now(timezone.utc).isoformat()

    client.post(
        "/api/sensors/bulk",
        headers=admin_hdrs,
        json={
            "readings": [
                {"asset_id": asset_id, "sensor_type": "temperature", "value": 98.0, "timestamp": now},
                {"asset_id": asset_id, "sensor_type": "vibration", "value": 9.8, "timestamp": now},
                {"asset_id": asset_id, "sensor_type": "pressure", "value": 14.0, "timestamp": now},
                {"asset_id": asset_id, "sensor_type": "power_consumption", "value": 50.0, "timestamp": now},
            ],
            "run_prediction": True,
        },
    )

    pred_res = client.get(f"/api/predictions/{asset_id}", headers=admin_hdrs)
    assert pred_res.status_code == 200
    pred = pred_res.json()
    assert pred["status"] == "ready"
    assert pred["health_score"] < 50.0
    assert pred["failure_probability"] > 0.5
    assert pred["predicted_rul_days"] >= 1.0
    assert pred["explanation_method"] in ("shap", "feature_deviation")
    assert len(pred["contributing_factors"]) >= 1
    assert pred["recommendation_source"] == "rule_based"
    assert "PUMP-402" in pred["recommendation_text"]
