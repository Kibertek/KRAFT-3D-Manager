from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_api_version_is_available() -> None:
    response = client.get("/api/v1")
    assert response.status_code == 200
    assert response.json()["version"] == "0.1.0"
