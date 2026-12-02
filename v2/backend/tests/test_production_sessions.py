from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app
from app.schemas.module_d import (
    ProductionSessionFail,
    ProductionSessionFinish,
    QualityControlInspectionCreate,
    SessionMaterialInput,
)

client = TestClient(app)


def test_print_session_routes_require_authentication() -> None:
    assert client.get("/api/v1/production/printers").status_code == 401
    assert client.get("/api/v1/production/jobs/1/sessions").status_code == 401
    assert client.post("/api/v1/production/jobs/1/sessions", json={
        "order_item_id": 1, "printer_id": 1, "operator_user_id": 1,
    }).status_code == 401


def test_session_finish_requires_positive_time_and_material() -> None:
    with pytest.raises(ValidationError):
        ProductionSessionFinish(actual_minutes=0, materials=[
            {"material_name": "PETG", "consumed_grams": "1.5"}
        ])
    with pytest.raises(ValidationError):
        SessionMaterialInput(material_name="PETG", consumed_grams=Decimal(0))
    with pytest.raises(ValidationError):
        ProductionSessionFinish(actual_minutes=12, produced_quantity=Decimal(0), materials=[
            {"material_name": "PETG", "consumed_grams": "1.5"}
        ])
    valid = ProductionSessionFinish(actual_minutes=12, produced_quantity=Decimal(3), materials=[
        {"material_name": "PETG", "consumed_grams": "1.5"}
    ])
    assert valid.produced_quantity == Decimal(3)


def test_failed_session_can_record_actual_time_and_material() -> None:
    payload = ProductionSessionFail(
        failure_reason="Layer shift",
        actual_minutes=37,
        materials=[{"material_name": "PETG", "consumed_grams": "4.25"}],
    )
    assert payload.actual_minutes == 37
    assert payload.materials[0].consumed_grams == Decimal("4.25")


def test_quality_control_requires_nonnegative_nonzero_quantities() -> None:
    with pytest.raises(ValidationError):
        QualityControlInspectionCreate(accepted_quantity="-0.1", rejected_quantity="1")
    with pytest.raises(ValidationError):
        QualityControlInspectionCreate(accepted_quantity="0", rejected_quantity="0")
    payload = QualityControlInspectionCreate(
        accepted_quantity="2", rejected_quantity="1", note="Один дефект"
    )
    assert payload.accepted_quantity == Decimal(2)
    assert payload.rejected_quantity == Decimal(1)


def test_quality_control_routes_require_authentication() -> None:
    assert client.get("/api/v1/production/jobs/1/quality-control").status_code == 401
    assert client.post("/api/v1/production/sessions/1/quality-control", json={
        "accepted_quantity": "1", "rejected_quantity": "0",
    }).status_code == 401
