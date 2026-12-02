from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_auth_me_requires_bearer_token() -> None:
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_login_route_is_registered() -> None:
    response = client.post("/api/v1/auth/login", json={"email": "not-an-email", "password": "x"})
    assert response.status_code == 422


def test_admin_user_list_requires_authentication() -> None:
    response = client.get("/api/v1/auth/users")
    assert response.status_code == 401


def test_admin_role_update_requires_authentication() -> None:
    response = client.put("/api/v1/auth/users/1/role", json={"role_code": "operator"})
    assert response.status_code == 401


def test_module_b_order_list_requires_authentication() -> None:
    response = client.get("/api/v1/module-b/orders")
    assert response.status_code == 401


def test_module_b_order_create_requires_authentication() -> None:
    response = client.post(
        "/api/v1/module-b/orders",
        json={
            "order_number": "TEST-1",
            "items": [
                {
                    "name_snapshot": "Test item",
                    "quantity": "1.000",
                    "unit_price": "10.00",
                }
            ],
        },
    )
    assert response.status_code == 401


def test_module_b_payment_creation_requires_authentication() -> None:
    response = client.post(
        "/api/v1/module-b/orders/1/payments",
        json={"amount": "10.00", "method": "cash"},
    )
    assert response.status_code == 401


def test_module_b_advance_list_requires_authentication() -> None:
    response = client.get("/api/v1/module-b/customers/1/advances")
    assert response.status_code == 401


def test_production_job_lookup_requires_authentication() -> None:
    response = client.get("/api/v1/production/orders/1/job")
    assert response.status_code == 401


def test_production_job_creation_requires_authentication() -> None:
    response = client.post("/api/v1/production/orders/1/job", json={})
    assert response.status_code == 401


def test_production_job_update_requires_authentication() -> None:
    response = client.patch("/api/v1/production/jobs/1", json={"status": "ready"})
    assert response.status_code == 401


def test_production_responsible_history_requires_authentication() -> None:
    response = client.get("/api/v1/production/jobs/1/responsible-history")
    assert response.status_code == 401
