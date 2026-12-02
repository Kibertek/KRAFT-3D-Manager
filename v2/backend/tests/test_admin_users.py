from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app

client = TestClient(app)


def _login(email: str, password: str) -> str:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return response.json()["access_token"]


def test_admin_user_management_flow() -> None:
    settings = get_settings()
    admin_email = "ci-admin@kraft3d.test"
    admin_password = "AdminPassword123!"
    operator_email = "ci-operator@kraft3d.test"
    operator_password = "OperatorPassword123!"

    # Bootstrap is allowed only once and rejects an incorrect secret.
    invalid_bootstrap = client.post(
        "/api/v1/auth/bootstrap-admin",
        json={
            "bootstrap_token": "x" * 24,
            "email": admin_email,
            "password": admin_password,
            "display_name": "CI Admin",
        },
    )
    assert invalid_bootstrap.status_code == 403

    bootstrap = client.post(
        "/api/v1/auth/bootstrap-admin",
        json={
            "bootstrap_token": settings.bootstrap_admin_token,
            "email": admin_email,
            "password": admin_password,
            "display_name": "CI Admin",
        },
    )
    assert bootstrap.status_code == 201
    admin_token = bootstrap.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}\n    admin_id = client.get("/api/v1/auth/me", headers=admin_headers).json()["id"]

    # The only administrator cannot remove their own admin role.
    last_admin = client.put(
        f"/api/v1/auth/users/{admin_id}/role",
        headers=admin_headers,
        json={"role_code": "operator"},
    )
    assert last_admin.status_code == 409

    created = client.post(
        "/api/v1/auth/users",
        headers=admin_headers,
        json={
            "email": operator_email,
            "password": operator_password,
            "display_name": "CI Operator",
            "role_code": "operator",
        },
    )
    assert created.status_code == 201
    operator_id = created.json()["id"]
    assert created.json()["role_codes"] == ["operator"]

    duplicate = client.post(
        "/api/v1/auth/users",
        headers=admin_headers,
        json={
            "email": operator_email,
            "password": operator_password,
            "display_name": "Duplicate",
            "role_code": "operator",
        },
    )
    assert duplicate.status_code == 409

    unknown_role = client.post(
        "/api/v1/auth/users",
        headers=admin_headers,
        json={
            "email": "ci-unknown-role@kraft3d.test",
            "password": operator_password,
            "display_name": "Unknown Role",
            "role_code": "not-a-role",
        },
    )
    assert unknown_role.status_code == 400

    users = client.get("/api/v1/auth/users", headers=admin_headers)
    assert users.status_code == 200
    assert {user["email"] for user in users.json()} >= {admin_email, operator_email}

    operator_token = _login(operator_email, operator_password)
    operator_headers = {"Authorization": f"Bearer {operator_token}"}
    assert client.get("/api/v1/auth/users", headers=operator_headers).status_code == 403
    assert (
        client.post(
            "/api/v1/auth/users",
            headers=operator_headers,
            json={
                "email": "ci-forbidden@kraft3d.test",
                "password": operator_password,
                "display_name": "Forbidden",
                "role_code": "viewer",
            },
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"/api/v1/auth/users/{operator_id}/role",
            headers=operator_headers,
            json={"role_code": "manager"},
        ).status_code
        == 403
    )

    promoted = client.put(
        f"/api/v1/auth/users/{operator_id}/role",
        headers=admin_headers,
        json={"role_code": "admin"},
    )
    assert promoted.status_code == 200
    assert promoted.json()["role_codes"] == ["admin"]

    demoted_original = client.put(
        f"/api/v1/auth/users/{admin_id}/role",
        headers=admin_headers,
        json={"role_code": "operator"},
    )
    assert demoted_original.status_code == 200
    assert demoted_original.json()["role_codes"] == ["operator"]

    promoted_token = _login(operator_email, operator_password)
    promoted_headers = {"Authorization": f"Bearer {promoted_token}"}
    final_admin = client.put(
        f"/api/v1/auth/users/{operator_id}/role",
        headers=promoted_headers,
        json={"role_code": "viewer"},
    )
    assert final_admin.status_code == 409
