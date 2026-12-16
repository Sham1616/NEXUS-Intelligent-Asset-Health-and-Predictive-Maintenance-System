from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient

from tests.conftest import auth_headers


def _create_asset(client: TestClient, hdrs: dict, code: str, asset_type: str, serial: str) -> int:
    res = client.post(
        "/api/assets",
        headers=hdrs,
        json={
            "asset_code": code,
            "name": f"Test {asset_type}",
            "asset_type": asset_type,
            "location": "Bay 1",
            "building": "Plant",
            "manufacturer": "Trane",
            "model_number": "M-100",
            "serial_number": serial,
            "installation_date": "2023-01-01",
        },
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_valid_bulk_ingestion_and_duplicate_handling(client: TestClient, test_users):
    admin_hdrs = auth_headers(test_users["admin"])
    asset_id = _create_asset(client, admin_hdrs, "PUMP-301", "Pump", "SN-301")
    ts = (datetime.now(timezone.utc) - timedelta(minutes=2)).isoformat()

    payload = {
        "readings": [
            {"asset_id": asset_id, "sensor_type": "temperature", "value": 58.2, "timestamp": ts},
            {"asset_id": asset_id, "sensor_type": "vibration", "value": 2.1, "timestamp": ts},
            {"asset_id": asset_id, "sensor_type": "pressure", "value": 6.4, "timestamp": ts},
            {"asset_id": asset_id, "sensor_type": "power_consumption", "value": 22.0, "timestamp": ts},
        ],
        "run_prediction": True,
    }
    res = client.post("/api/sensors/bulk", headers=admin_hdrs, json=payload)
    assert res.status_code == 200
    body = res.json()
    assert body["accepted_count"] == 4
    assert body["duplicate_count"] == 0
    assert body["predictions_triggered"] == 1

    # Resubmitting identical timestamp & sensor_type is deduplicated
    dup_res = client.post("/api/sensors/bulk", headers=admin_hdrs, json=payload)
    assert dup_res.status_code == 200
    assert dup_res.json()["duplicate_count"] == 4
    assert dup_res.json()["accepted_count"] == 0


def test_invalid_chiller_negative_temperature_rejected_and_logged(client: TestClient, test_users):
    admin_hdrs = auth_headers(test_users["admin"])
    chiller_id = _create_asset(client, admin_hdrs, "CHIL-301", "Chiller", "SN-C301")

    res = client.post(
        "/api/sensors/ingest",
        headers=admin_hdrs,
        json={"asset_id": chiller_id, "sensor_type": "temperature", "value": -12.5},
    )
    assert res.status_code == 422

    rejected_res = client.get(f"/api/sensors/rejected?asset_id={chiller_id}", headers=admin_hdrs)
    assert rejected_res.status_code == 200
    rejected = rejected_res.json()
    assert len(rejected) == 1
    assert "physical operating bounds" in rejected[0]["rejection_reason"]


def test_csv_upload_validation_and_empty_csv(client: TestClient, test_users):
    admin_hdrs = auth_headers(test_users["admin"])
    _create_asset(client, admin_hdrs, "GEN-301", "Generator", "SN-G301")

    # Empty CSV rejected
    empty_res = client.post(
        "/api/sensors/upload-csv",
        headers=admin_hdrs,
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert empty_res.status_code == 422

    # Valid + invalid mixed rows
    ts = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    csv_content = (
        "asset_code,sensor_type,value,timestamp\n"
        f"GEN-301,temperature,78.5,{ts}\n"
        f"GEN-301,vibration,not_a_number,{ts}\n"
        f"GEN-301,pressure,4.8,{ts}\n"
        f"GEN-301,vibration,9999.0,{ts}\n"
    ).encode("utf-8")

    upload_res = client.post(
        "/api/sensors/upload-csv",
        headers=admin_hdrs,
        files={"file": ("telemetry.csv", csv_content, "text/csv")},
    )
    assert upload_res.status_code == 200
    data = upload_res.json()
    assert data["accepted_count"] == 2
    assert data["rejected_count"] == 2


def test_delayed_and_stale_readings_detected(client: TestClient, test_users):
    admin_hdrs = auth_headers(test_users["admin"])
    asset_id = _create_asset(client, admin_hdrs, "AHU-301", "AHU", "SN-A301")
    old_ts = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()

    res = client.post(
        "/api/sensors/bulk",
        headers=admin_hdrs,
        json={
            "readings": [
                {"asset_id": asset_id, "sensor_type": "temperature", "value": 22.0, "timestamp": old_ts},
                {"asset_id": asset_id, "sensor_type": "vibration", "value": 1.4, "timestamp": old_ts},
                {"asset_id": asset_id, "sensor_type": "pressure", "value": 1.3, "timestamp": old_ts},
            ],
            "run_prediction": True,
        },
    )
    assert res.status_code == 200
    assert res.json()["late_count"] == 3

    summary = client.get(f"/api/sensors/{asset_id}", headers=admin_hdrs).json()
    assert summary["is_stale"] is True
    assert summary["last_sensor_at"] is not None

    pred = client.get(f"/api/predictions/{asset_id}", headers=admin_hdrs).json()
    assert pred["status"] == "stale_data"
    assert pred["is_stale"] is True


def test_stale_delayed_simulator_profile_produces_late_and_stale_telemetry(client: TestClient, test_users, db_session):
    from app.simulator.engine import simulator_manager

    admin_hdrs = auth_headers(test_users["admin"])
    res = client.post(
        "/api/assets",
        headers=admin_hdrs,
        json={
            "asset_code": "PUMP-STALE-1",
            "name": "Stale Sim Pump",
            "asset_type": "Pump",
            "location": "Bay 9",
            "building": "Plant",
            "manufacturer": "Grundfos",
            "model_number": "CR-10",
            "serial_number": "SN-STALE-1",
            "installation_date": "2023-01-01",
            "simulation_profile": "stale_delayed",
        },
    )
    assert res.status_code == 201
    asset_id = res.json()["id"]

    simulator_manager.run_once(db=db_session, asset_ids=[asset_id])
    simulator_manager.run_once(db=db_session, asset_ids=[asset_id])

    summary = client.get(f"/api/sensors/{asset_id}", headers=admin_hdrs).json()
    assert summary["is_stale"] is True

    pred = client.get(f"/api/predictions/{asset_id}", headers=admin_hdrs).json()
    assert pred["status"] != "ready"
