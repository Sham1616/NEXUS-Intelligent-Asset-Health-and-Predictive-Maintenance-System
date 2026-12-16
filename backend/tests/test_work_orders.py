from datetime import datetime, timezone
from fastapi.testclient import TestClient

from tests.conftest import auth_headers


def test_work_order_creation_assignment_tech_auth_and_completion(client: TestClient, test_users):
    admin_hdrs = auth_headers(test_users["admin"])
    mgr_hdrs = auth_headers(test_users["manager"])
    tech1_hdrs = auth_headers(test_users["tech1"])
    tech2_hdrs = auth_headers(test_users["tech2"])

    asset_id = client.post(
        "/api/assets",
        headers=admin_hdrs,
        json={
            "asset_code": "CHIL-601",
            "name": "WO Test Chiller",
            "asset_type": "Chiller",
            "location": "Mezzanine",
            "building": "Central",
            "manufacturer": "York",
            "model_number": "Y-500",
            "serial_number": "SN-C601",
            "installation_date": "2022-03-01",
        },
    ).json()["id"]

    # Create critical alert via critical telemetry -> should auto-create 1 work order
    now = datetime.now(timezone.utc).isoformat()
    client.post(
        "/api/sensors/bulk",
        headers=admin_hdrs,
        json={
            "readings": [
                {"asset_id": asset_id, "sensor_type": "temperature", "value": 34.0, "timestamp": now},
                {"asset_id": asset_id, "sensor_type": "vibration", "value": 9.2, "timestamp": now},
                {"asset_id": asset_id, "sensor_type": "pressure", "value": 20.0, "timestamp": now},
                {"asset_id": asset_id, "sensor_type": "power_consumption", "value": 220.0, "timestamp": now},
            ],
            "run_prediction": True,
        },
    )

    wos = client.get(f"/api/work-orders?asset_id={asset_id}", headers=mgr_hdrs).json()
    assert len(wos) >= 1
    wo = wos[0]

    # Assign to tech1
    assign_res = client.post(
        f"/api/work-orders/{wo['id']}/assign",
        headers=mgr_hdrs,
        json={"technician_id": test_users["tech1"].id, "notes": "Inspect compressor bearings."},
    )
    assert assign_res.status_code == 200
    assert assign_res.json()["status"] == "Assigned"
    current_version = assign_res.json()["version"]

    # Tech2 cannot view or update Tech1's work order
    assert client.get(f"/api/work-orders/{wo['id']}", headers=tech2_hdrs).status_code == 403
    assert (
        client.post(
            f"/api/work-orders/{wo['id']}/complete",
            headers=tech2_hdrs,
            json={"completion_report": "Unauthorized completion attempt"},
        ).status_code
        == 403
    )

    # Tech1 updates to In Progress
    prog_res = client.put(
        f"/api/work-orders/{wo['id']}",
        headers=tech1_hdrs,
        json={"status": "In Progress", "version": current_version},
    )
    assert prog_res.status_code == 200
    new_version = prog_res.json()["version"]

    # Stale version conflict test (simultaneous update)
    stale_res = client.put(
        f"/api/work-orders/{wo['id']}",
        headers=tech1_hdrs,
        json={"maintenance_notes": "Stale edit", "version": current_version},
    )
    assert stale_res.status_code == 409

    # Tech1 completes work order
    comp_res = client.post(
        f"/api/work-orders/{wo['id']}/complete",
        headers=tech1_hdrs,
        json={
            "completion_report": "Replaced worn compressor bearing and rebalanced rotor.",
            "parts_replaced": "SKF-7310 bearing set",
            "downtime_hours": 3.5,
            "resolve_related_alert": True,
            "version": new_version,
        },
    )
    assert comp_res.status_code == 200
    assert comp_res.json()["status"] == "Completed"

    # Maintenance history recorded
    hist = client.get(f"/api/assets/{asset_id}/maintenance-history", headers=mgr_hdrs).json()
    assert len(hist) == 1
    assert hist[0]["parts_replaced"] == "SKF-7310 bearing set"

    # Related alert resolved
    if wo["alert_id"]:
        alerts = client.get(f"/api/alerts?asset_id={asset_id}", headers=mgr_hdrs).json()
        linked = next(a for a in alerts if a["id"] == wo["alert_id"])
        assert linked["status"] == "Resolved"
