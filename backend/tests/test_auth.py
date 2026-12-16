from fastapi.testclient import TestClient

from tests.conftest import auth_headers


def test_register_and_login_success(client: TestClient):
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "newtech@nexus.io",
            "full_name": "Alex Rivera",
            "password": "StrongPassword1!",
            "role": "technician",
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["email"] == "newtech@nexus.io"
    assert data["role"] == "technician"

    login = client.post(
        "/api/auth/login",
        json={"email": "newtech@nexus.io", "password": "StrongPassword1!"},
    )
    assert login.status_code == 200
    token_data = login.json()
    assert "access_token" in token_data
    assert token_data["user"]["email"] == "newtech@nexus.io"

    me = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "newtech@nexus.io"


def test_public_register_ignores_privileged_roles_and_assigns_technician(client: TestClient):
    for attempted_role, email in [
        ("admin", "attempt_admin@nexus.io"),
        ("maintenance_manager", "attempt_mgr@nexus.io"),
    ]:
        res = client.post(
            "/api/auth/register",
            json={
                "email": email,
                "full_name": "Attempted Escalation",
                "password": "StrongPassword1!",
                "role": attempted_role,
            },
        )
        assert res.status_code == 201
        assert res.json()["role"] == "technician"


def test_invalid_credentials_rejected(client: TestClient, test_users):
    res = client.post(
        "/api/auth/login",
        json={"email": test_users["admin"].email, "password": "WrongPassword!"},
    )
    assert res.status_code == 401


def test_role_based_restrictions_and_logout(client: TestClient, test_users):
    # Unauthenticated access blocked
    assert client.get("/api/assets").status_code == 401

    # Technician cannot create assets or list users
    tech_hdrs = auth_headers(test_users["tech1"])
    create_asset_res = client.post(
        "/api/assets",
        headers=tech_hdrs,
        json={
            "asset_code": "PUMP-999",
            "name": "Unauthorized Pump",
            "asset_type": "Pump",
            "location": "Bay 1",
            "building": "Plant",
            "manufacturer": "Grundfos",
            "model_number": "CR-1",
            "serial_number": "SN-999",
            "installation_date": "2024-01-01",
        },
    )
    assert create_asset_res.status_code == 403
    assert client.get("/api/users", headers=tech_hdrs).status_code == 403

    # Manager cannot manage users or delete assets
    mgr_hdrs = auth_headers(test_users["manager"])
    assert client.post(
        "/api/users",
        headers=mgr_hdrs,
        json={
            "email": "someone@nexus.io",
            "full_name": "Someone",
            "password": "Password123!",
            "role": "technician",
        },
    ).status_code == 403

    # Logout invalidates token
    login_res = client.post(
        "/api/auth/login",
        json={"email": test_users["admin"].email, "password": "AdminPass123!"},
    )
    token = login_res.json()["access_token"]
    hdrs = {"Authorization": f"Bearer {token}"}
    assert client.post("/api/auth/logout", headers=hdrs).status_code == 200
    assert client.get("/api/auth/me", headers=hdrs).status_code == 401
