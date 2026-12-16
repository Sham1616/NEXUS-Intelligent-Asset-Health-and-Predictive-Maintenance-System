from fastapi.testclient import TestClient

from tests.conftest import auth_headers


def _sample_asset(code: str = "PUMP-101", serial: str = "SN-PUMP-101") -> dict:
    return {
        "asset_code": code,
        "name": "Primary Cooling Pump",
        "asset_type": "Pump",
        "description": "Main circulation pump",
        "location": "Basement Room 1",
        "building": "Tower A",
        "manufacturer": "Grundfos",
        "model_number": "CR-64",
        "serial_number": serial,
        "installation_date": "2023-05-10",
    }


def test_asset_creation_retrieval_and_filtering(client: TestClient, test_users):
    admin_hdrs = auth_headers(test_users["admin"])
    res = client.post("/api/assets", headers=admin_hdrs, json=_sample_asset())
    assert res.status_code == 201
    asset = res.json()
    assert asset["asset_code"] == "PUMP-101"
    assert asset["prediction_status"] == "insufficient_data"
    assert asset["health_score"] is None

    # Retrieval by ID
    get_res = client.get(f"/api/assets/{asset['id']}", headers=admin_hdrs)
    assert get_res.status_code == 200
    assert get_res.json()["name"] == "Primary Cooling Pump"

    # Search and filter
    list_res = client.get("/api/assets?search=PUMP-101&asset_type=Pump", headers=admin_hdrs)
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 1


def test_duplicate_asset_identifiers_rejected(client: TestClient, test_users):
    admin_hdrs = auth_headers(test_users["admin"])
    assert client.post("/api/assets", headers=admin_hdrs, json=_sample_asset("PUMP-201", "SN-201")).status_code == 201

    # Duplicate asset_code
    dup_code = client.post("/api/assets", headers=admin_hdrs, json=_sample_asset("PUMP-201", "SN-202"))
    assert dup_code.status_code == 409

    # Duplicate serial_number
    dup_sn = client.post("/api/assets", headers=admin_hdrs, json=_sample_asset("PUMP-202", "SN-201"))
    assert dup_sn.status_code == 409


def test_invalid_asset_data_rejected(client: TestClient, test_users):
    admin_hdrs = auth_headers(test_users["admin"])
    bad_payload = _sample_asset("BAD CODE WITH SPACES!", "SN-BAD")
    bad_payload["asset_type"] = "InvalidType"
    res = client.post("/api/assets", headers=admin_hdrs, json=bad_payload)
    assert res.status_code == 422
