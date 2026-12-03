from collections.abc import Iterator
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import (
    Customer,
    CustomerAdvance,
    FinanceTransaction,
    Order,
    OrderPayment,
)
from app.db.session import engine
from app.services.module_b import (
    allocate_customer_advance,
    order_payment_summary,
    record_order_payment,
    refund_customer_advance,
    refund_order_payment,
)


@pytest.fixture
def db_session() -> Iterator[Session]:
    """Run committed service operations inside a rollback-only outer transaction."""
    connection = engine.connect()
    transaction = connection.begin()
    test_session = sessionmaker(
        bind=connection,
        class_=Session,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )()
    try:
        yield test_session
    finally:
        test_session.close()
        transaction.rollback()
        connection.close()


def test_complete_customer_payment_advance_and_refund_cycle(db_session: Session) -> None:
    customer = Customer(name="Finance integration customer")
    db_session.add(customer)
    db_session.flush()

    original_order = Order(
        order_number="FINANCE-INT-001",
        customer_id=customer.id,
        total_amount=Decimal("100.00"),
    )
    next_order = Order(
        order_number="FINANCE-INT-002",
        customer_id=customer.id,
        total_amount=Decimal("50.00"),
    )
    db_session.add_all([original_order, next_order])
    db_session.flush()

    payment = record_order_payment(
        db_session,
        order_id=original_order.id,
        amount=Decimal("120.00"),
        method="cash",
    )

    advance = db_session.scalar(
        select(CustomerAdvance).where(
            CustomerAdvance.source_order_payment_id == payment.id
        )
    )
    assert advance is not None
    assert advance.original_amount == Decimal("20.00")
    assert advance.balance_amount == Decimal("20.00")
    assert original_order.payment_status == "paid"
    assert order_payment_summary(db_session, original_order.id) == {
        "total_amount": Decimal("100.00"),
        "applied_amount": Decimal("100.00"),
        "amount_due": Decimal("0.00"),
        "payment_status": "paid",
    }

    allocate_customer_advance(
        db_session,
        advance_id=advance.id,
        order_id=next_order.id,
        amount=Decimal("15.00"),
    )
    assert advance.balance_amount == Decimal("5.00")
    assert order_payment_summary(db_session, next_order.id) == {
        "total_amount": Decimal("50.00"),
        "applied_amount": Decimal("15.00"),
        "amount_due": Decimal("35.00"),
        "payment_status": "partially_paid",
    }

    refund_order_payment(
        db_session,
        payment_id=payment.id,
        amount=Decimal("10.00"),
        reason="Partial order refund",
    )
    assert payment.refunded_amount == Decimal("10.00")
    assert order_payment_summary(db_session, original_order.id)["applied_amount"] == Decimal(
        "90.00"
    )
    assert original_order.payment_status == "partially_paid"

    with pytest.raises(ValueError, match="Refund exceeds"):
        refund_order_payment(
            db_session,
            payment_id=payment.id,
            amount=Decimal("91.00"),
            reason="Exceeds refundable amount",
        )

    refund_order_payment(
        db_session,
        payment_id=payment.id,
        amount=Decimal("90.00"),
        reason="Remaining refundable amount",
    )
    assert payment.refunded_amount == Decimal("100.00")
    assert original_order.payment_status == "refunded"
    assert order_payment_summary(db_session, original_order.id)["applied_amount"] == Decimal(
        "0.00"
    )

    refund_customer_advance(
        db_session,
        advance_id=advance.id,
        amount=Decimal("5.00"),
        reason="Return unused customer advance",
    )
    assert advance.balance_amount == Decimal("0.00")

    transactions = list(
        db_session.scalars(
            select(FinanceTransaction).order_by(FinanceTransaction.id)
        )
    )
    assert [(row.direction, row.category, row.amount) for row in transactions] == [
        ("income", "order_payment", Decimal("120.00")),
        ("expense", "order_payment_refund", Decimal("10.00")),
        ("expense", "order_payment_refund", Decimal("90.00")),
        ("expense", "customer_advance_refund", Decimal("5.00")),
    ]

    persisted_payment = db_session.get(OrderPayment, payment.id)
    assert persisted_payment is not None
    assert persisted_payment.refunded_amount == Decimal("100.00")
