from datetime import datetime, timezone
from fastapi.testclient import TestClient

from app.ml.train import train_and_save_models
from tests.conftest import auth_headers


def test_token_refresh_revokes_old_token_and_issues_new(client: TestClient, test_users):
    login = client.post(
        "/api/auth/login",
        json={"email": test_users["admin"].email, "password": "AdminPass123!"},
    )
    assert login.status_code == 200
    old_token = login.json()["access_token"]

    ref = client.post("/api/auth/refresh", headers={"Authorization": f"Bearer {old_token}"})
    assert ref.status_code == 200
    new_token = ref.json()["access_token"]
    assert new_token != old_token

    # Old token is now revoked; new token works
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {old_token}"}).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {new_token}"}).status_code == 200


def test_safe_asset_deletion_blocked_when_active_work_order_exists(client: TestClient, test_users):
    admin_hdrs = auth_headers(test_users["admin"])
    asset_id = client.post(
        "/api/assets",
        headers=admin_hdrs,
        json={
            "asset_code": "PUMP-701",
            "name": "Protected Pump",
            "asset_type": "Pump",
            "location": "Bay 7",
            "building": "Plant",
            "manufacturer": "KSB",
            "model_number": "K-700",
            "serial_number": "SN-P701",
            "installation_date": "2023-01-01",
        },
    ).json()["id"]

    wo_res = client.post(
        "/api/work-orders",
        headers=admin_hdrs,
        json={
            "asset_id": asset_id,
            "title": "Active repair",
            "description": "Replace mechanical seal",
            "priority": "High",
        },
    )
    assert wo_res.status_code == 201

    del_res = client.delete(f"/api/assets/{asset_id}", headers=admin_hdrs)
    assert del_res.status_code == 409


def test_notifications_created_on_critical_alert_and_wo_assignment(client: TestClient, test_users):
    admin_hdrs = auth_headers(test_users["admin"])
    tech1_hdrs = auth_headers(test_users["tech1"])

    asset_id = client.post(
        "/api/assets",
        headers=admin_hdrs,
        json={
            "asset_code": "GEN-701",
            "name": "Notif Test Gen",
            "asset_type": "Generator",
            "location": "Annex",
            "building": "Power",
            "manufacturer": "Cat",
            "model_number": "C32",
            "serial_number": "SN-G701",
            "installation_date": "2023-01-01",
        },
    ).json()["id"]

    now = datetime.now(timezone.utc).isoformat()
    client.post(
        "/api/sensors/bulk",
        headers=admin_hdrs,
        json={
            "readings": [
                {"asset_id": asset_id, "sensor_type": "temperature", "value": 125.0, "timestamp": now},
                {"asset_id": asset_id, "sensor_type": "vibration", "value": 12.5, "timestamp": now},
                {"asset_id": asset_id, "sensor_type": "pressure", "value": 10.5, "timestamp": now},
                {"asset_id": asset_id, "sensor_type": "power_consumption", "value": 490.0, "timestamp": now},
            ],
            "run_prediction": True,
        },
    )

    adm_notifs = client.get("/api/notifications", headers=admin_hdrs).json()
    assert len(adm_notifs) >= 1

    # Mark all read
    read_res = client.post("/api/notifications/read-all", headers=admin_hdrs)
    assert read_res.status_code == 200
    assert len(client.get("/api/notifications?unread_only=true", headers=admin_hdrs).json()) == 0

    # Assign WO to tech1 -> tech1 receives notification
    wos = client.get(f"/api/work-orders?asset_id={asset_id}", headers=admin_hdrs).json()
    assert len(wos) >= 1
    client.post(
        f"/api/work-orders/{wos[0]['id']}/assign",
        headers=admin_hdrs,
        json={"technician_id": test_users["tech1"].id},
    )
    tech_notifs = client.get("/api/notifications?unread_only=true", headers=tech1_hdrs).json()
    assert len(tech_notifs) >= 1


def test_ml_model_comparison_rf_and_gb(tmp_path):
    m_path = tmp_path / "bundle.joblib"
    met_path = tmp_path / "metrics.json"
    metrics = train_and_save_models(model_path=m_path, metrics_path=met_path, n_samples=600)
    assert len(metrics["model_comparison"]) == 2
    algos = {m["algorithm"] for m in metrics["model_comparison"]}
    assert algos == {"RandomForestClassifier", "GradientBoostingClassifier"}
    assert metrics["selected_classifier"] in algos


def test_production_security_rejects_default_secrets():
    import pytest
    from app.core.config import Settings

    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(
            ENVIRONMENT="production",
            SECRET_KEY="change-this-to-a-strong-random-secret-key-at-least-32-chars",
            DATABASE_URL="postgresql+psycopg2://prod_user:strong_pw@db:5432/nexus",
        )

    with pytest.raises(ValueError, match="DATABASE_URL"):
        Settings(
            ENVIRONMENT="production",
            SECRET_KEY="x" * 40,
            DATABASE_URL="postgresql+psycopg2://nexus:nexus_password@db:5432/nexus_db",
        )


def test_simulator_error_tracking_and_recovery(db_session):
    from datetime import date
    import pytest
    from unittest.mock import patch
    from app.models.asset import Asset
    from app.simulator.engine import simulator_manager

    asset = Asset(
        asset_code="PUMP-SIM-ERR",
        name="Sim Error Pump",
        asset_type="Pump",
        location="Bay 1",
        building="Plant",
        manufacturer="KSB",
        model_number="K-1",
        serial_number="SN-SIM-ERR",
        installation_date=date(2023, 1, 1),
    )
    db_session.add(asset)
    db_session.commit()

    with patch("app.simulator.engine.ingest_bulk_readings", side_effect=RuntimeError("Transient DB error")):
        with pytest.raises(RuntimeError):
            simulator_manager.run_once(db=db_session)

    st_err = simulator_manager.status(db=db_session)
    assert st_err.last_error == "Transient DB error"
    assert st_err.consecutive_errors >= 1

    simulator_manager.run_once(db=db_session)
    st_ok = simulator_manager.status(db=db_session)
    assert st_ok.last_error is None
    assert st_ok.consecutive_errors == 0
