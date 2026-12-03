from decimal import Decimal

import pytest

from app.services.module_b import (
    net_order_funds,
    payment_refundable_amount,
    payment_status,
    payment_summary_values,
    record_order_payment,
    validate_order_total,
)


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


def test_overpayment_is_excluded_from_order_funds_until_advance_allocation() -> None:
    # 120 received for a 100 order: 20 is held as advance, not counted twice.
    assert net_order_funds(
        Decimal("120.00"), Decimal("20.00"), Decimal("0.00")
    ) == Decimal("100.00")
    # Allocating that 20 to a different order applies it there once.
    assert net_order_funds(Decimal("0.00"), Decimal("0.00"), Decimal("20.00")) == Decimal("20.00")


@pytest.mark.parametrize(
    ("payment", "refunded", "advance", "expected"),
    [
        (Decimal("120.00"), Decimal("0.00"), Decimal("20.00"), Decimal("100.00")),
        (Decimal("120.00"), Decimal("5.00"), Decimal("20.00"), Decimal("95.00")),
        (Decimal("100.00"), Decimal("100.00"), Decimal("0.00"), Decimal("0.00")),
        (Decimal("100.00"), Decimal("90.00"), Decimal("20.00"), Decimal("0.00")),
    ],
)
def test_payment_refundable_amount_excludes_refunds_and_customer_advance(
    payment: Decimal, refunded: Decimal, advance: Decimal, expected: Decimal
) -> None:
    assert payment_refundable_amount(payment, refunded, advance) == expected


@pytest.mark.parametrize(
    ("total", "applied", "due", "expected_status"),
    [
        (Decimal("100.00"), Decimal("0.00"), Decimal("100.00"), "unpaid"),
        (Decimal("100.00"), Decimal("35.00"), Decimal("65.00"), "partially_paid"),
        (Decimal("100.00"), Decimal("100.00"), Decimal("0.00"), "paid"),
        (Decimal("100.00"), Decimal("110.00"), Decimal("0.00"), "overpaid"),
    ],
)
def test_payment_summary_uses_order_applied_funds(
    total: Decimal, applied: Decimal, due: Decimal, expected_status: str
) -> None:
    summary = payment_summary_values(total, applied)
    assert summary == {
        "total_amount": total,
        "applied_amount": applied,
        "amount_due": due,
        "payment_status": expected_status,
    }


@pytest.mark.parametrize(
    ("total", "applied"),
    [
        (Decimal("100.00"), Decimal("100.00")),
        (Decimal("120.00"), Decimal("100.00")),
        (Decimal("100.00"), Decimal("0.00")),
    ],
)
def test_order_total_may_equal_or_exceed_applied_funds(
    total: Decimal, applied: Decimal
) -> None:
    validate_order_total(total, applied)


def test_order_total_cannot_fall_below_applied_funds() -> None:
    with pytest.raises(ValueError, match="funds already applied"):
        validate_order_total(Decimal("99.99"), Decimal("100.00"))
