from decimal import Decimal

import pytest

from app.services.module_b import payment_status, record_order_payment


@pytest.mark.parametrize(
    ("total", "received", "expected"),
    [
        (Decimal("100.00"), Decimal("0.00"), "unpaid"),
        (Decimal("100.00"), Decimal("40.00"), "partially_paid"),
        (Decimal("100.00"), Decimal("100.00"), "paid"),
        (Decimal("100.00"), Decimal("120.00"), "overpaid"),
        (Decimal("0.00"), Decimal("0.00"), "unpaid"),
    ],
)
def test_payment_status(total: Decimal, received: Decimal, expected: str) -> None:
    assert payment_status(total, received) == expected


def test_payment_service_rejects_nonpositive_amount_before_database_access() -> None:
    with pytest.raises(ValueError, match="positive"):
        record_order_payment(
            None,  # type: ignore[arg-type]
            order_id=1,
            amount=Decimal("0.00"),
            method="cash",
        )


def test_payment_service_requires_method_before_database_access() -> None:
    with pytest.raises(ValueError, match="method"):
        record_order_payment(
            None,  # type: ignore[arg-type]
            order_id=1,
            amount=Decimal("1.00"),
            method=" ",
        )
