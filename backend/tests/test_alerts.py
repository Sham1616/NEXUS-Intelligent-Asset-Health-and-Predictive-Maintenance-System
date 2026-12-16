from datetime import datetime, timezone
from fastapi.testclient import TestClient

from tests.conftest import auth_headers


def test_alert_generation_deduplication_and_resolution(client: TestClient, test_users):
    admin_hdrs = auth_headers(test_users["admin"])
    asset_id = client.post(
        "/api/assets",
        headers=admin_hdrs,
        json={
            "asset_code": "PUMP-501",
            "name": "Alert Test Pump",
            "asset_type": "Pump",
            "location": "Bay 4",
            "building": "Plant",
            "manufacturer": "KSB",
            "model_number": "K-10",
            "serial_number": "SN-P501",
            "installation_date": "2022-06-01",
        },
    ).json()["id"]

    t1 = datetime.now(timezone.utc).isoformat()
    client.post(
        "/api/sensors/bulk",
        headers=admin_hdrs,
        json={
            "readings": [
                {"asset_id": asset_id, "sensor_type": "temperature", "value": 100.0, "timestamp": t1},
                {"asset_id": asset_id, "sensor_type": "vibration", "value": 10.2, "timestamp": t1},
                {"asset_id": asset_id, "sensor_type": "pressure", "value": 14.2, "timestamp": t1},
                {"asset_id": asset_id, "sensor_type": "power_consumption", "value": 52.0, "timestamp": t1},
            ],
            "run_prediction": True,
        },
    )

    alerts1 = client.get(f"/api/alerts?asset_id={asset_id}", headers=admin_hdrs).json()
    assert len(alerts1) >= 1
    crit_alert = next(a for a in alerts1 if a["alert_type"] == "critical_health")
    assert crit_alert["severity"] == "Critical"
    assert crit_alert["occurrence_count"] == 1
    initial_count = len(alerts1)

    # Trigger prediction again with same critical issue -> should deduplicate, not create new alerts
    client.post(f"/api/predictions/{asset_id}/run", headers=admin_hdrs)
    alerts2 = client.get(f"/api/alerts?asset_id={asset_id}", headers=admin_hdrs).json()
    assert len(alerts2) == initial_count
    crit_alert2 = next(a for a in alerts2 if a["id"] == crit_alert["id"])
    assert crit_alert2["occurrence_count"] == 2

    # Acknowledge & resolve
    ack_res = client.post(f"/api/alerts/{crit_alert['id']}/acknowledge", headers=admin_hdrs)
    assert ack_res.status_code == 200
    assert ack_res.json()["status"] == "Acknowledged"

    res_res = client.post(f"/api/alerts/{crit_alert['id']}/resolve", headers=admin_hdrs)
    assert res_res.status_code == 200
    assert res_res.json()["status"] == "Resolved"

    # Re-running while issue remains creates a genuinely new open alert
    client.post(f"/api/predictions/{asset_id}/run", headers=admin_hdrs)
    alerts3 = client.get(f"/api/alerts?asset_id={asset_id}&status=Open", headers=admin_hdrs).json()
    assert any(a["alert_type"] == "critical_health" and a["id"] != crit_alert["id"] for a in alerts3)
