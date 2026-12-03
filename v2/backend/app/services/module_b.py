from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    CustomerAdvance,
    CustomerAdvanceAllocation,
    CustomerAdvanceRefund,
    FinanceTransaction,
    Order,
    OrderItem,
    OrderPayment,
    OrderPaymentRefund,
)

ZERO = Decimal("0.00")


def net_order_funds(
    payment_total: Decimal, advance_total: Decimal, allocations: Decimal
) -> Decimal:
    """Count only funds applied to orders, excluding overpayment held as customer advance."""
    return payment_total - advance_total + allocations


def payment_refundable_amount(
    payment_amount: Decimal, refunded_amount: Decimal, advance_amount: Decimal
) -> Decimal:
    """Return the part of a payment not already refunded or converted to customer advance."""
    return max(payment_amount - refunded_amount - advance_amount, ZERO)


def payment_summary_values(total: Decimal, applied: Decimal) -> dict[str, Decimal | str]:
    """Build the display summary from order-applied funds, not gross payment receipts."""
    return {
        "total_amount": total,
        "applied_amount": applied,
        "amount_due": max(total - applied, ZERO),
        "payment_status": payment_status(total, applied),
    }


def order_payment_summary(db: Session, order_id: int) -> dict[str, Decimal | str]:
    """Return the exact order-applied funds and remaining balance, including advance allocations."""
    order = db.get(Order, order_id)
    if order is None:
        raise ValueError("Order not found")
    return payment_summary_values(order.total_amount, _net_received(db, order_id))


def validate_order_total(total: Decimal, applied_amount: Decimal) -> None:
    """Prevent order edits from turning already-applied funds into untracked overpayment."""
    if total < applied_amount:
        raise ValueError("Order total cannot be lower than funds already applied")


def payment_status(total: Decimal, net_received: Decimal) -> str:
    """Return the order payment state from the order total and net applied funds."""
    if net_received <= ZERO:
        return "unpaid"
    if net_received < total:
        return "partially_paid"
    if net_received == total:
        return "paid"
    return "overpaid"


def refresh_order_total(db: Session, order_id: int) -> Order:
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise ValueError("Order not found")

    total = db.scalar(
        select(func.coalesce(func.sum(OrderItem.line_total), ZERO)).where(
            OrderItem.order_id == order_id
        )
    )
    order.total_amount = total or ZERO
    net_received = _net_received(db, order_id)
    validate_order_total(order.total_amount, net_received)
    order.payment_status = payment_status(order.total_amount, net_received)
    db.commit()
    db.refresh(order)
    return order


def record_order_payment(
    db: Session,
    *,
    order_id: int,
    amount: Decimal,
    method: str,
    received_by: int | None = None,
    external_reference: str | None = None,
    note: str | None = None,
) -> OrderPayment:
    if amount <= ZERO:
        raise ValueError("Payment amount must be positive")
    if not method.strip():
        raise ValueError("Payment method is required")

    try:
        order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
        if order is None:
            raise ValueError("Order not found")

        applied_before = _net_received(db, order_id)
        due = max(order.total_amount - applied_before, ZERO)
        excess = max(amount - due, ZERO)
        if excess > ZERO and order.customer_id is None:
            raise ValueError("Overpayment requires an order customer")

        payment = OrderPayment(
            order_id=order.id,
            amount=amount,
            method=method.strip(),
            received_by=received_by,
            external_reference=external_reference,
            note=note,
        )
        db.add(payment)
        db.flush()

        db.add(
            FinanceTransaction(
                direction="income",
                amount=amount,
                category="order_payment",
                source_type="order_payment",
                source_id=str(payment.id),
                description=f"Payment for order {order.order_number}",
                created_by=received_by,
            )
        )
        if excess > ZERO:
            db.add(
                CustomerAdvance(
                    customer_id=order.customer_id,
                    original_amount=excess,
                    balance_amount=excess,
                    source_order_payment_id=payment.id,
                    note=f"Overpayment from order {order.order_number}",
                    created_by=received_by,
                )
            )

        order.payment_status = payment_status(order.total_amount, applied_before + amount - excess)
        db.commit()
        db.refresh(payment)
        return payment
    except Exception:
        db.rollback()
        raise


def refund_order_payment(
    db: Session,
    *,
    payment_id: int,
    amount: Decimal,
    reason: str,
    refunded_by: int | None = None,
) -> OrderPaymentRefund:
    if amount <= ZERO:
        raise ValueError("Refund amount must be positive")
    if not reason.strip():
        raise ValueError("Refund reason is required")

    try:
        payment = db.scalar(
            select(OrderPayment).where(OrderPayment.id == payment_id).with_for_update()
        )
        if payment is None:
            raise ValueError("Payment not found")
        advance_from_payment = db.scalar(
            select(func.coalesce(func.sum(CustomerAdvance.original_amount), ZERO)).where(
                CustomerAdvance.source_order_payment_id == payment.id
            )
        ) or ZERO
        available = payment_refundable_amount(
            payment.amount, payment.refunded_amount, advance_from_payment
        )
        if amount > available:
            raise ValueError("Refund exceeds the order-applied portion of the payment")

        refund = OrderPaymentRefund(
            order_payment_id=payment.id,
            amount=amount,
            reason=reason.strip(),
            refunded_by=refunded_by,
        )
        db.add(refund)
        payment.refunded_amount += amount
        db.flush()
        db.add(
            FinanceTransaction(
                direction="expense",
                amount=amount,
                category="order_payment_refund",
                source_type="order_payment_refund",
                source_id=str(refund.id),
                description=reason.strip(),
                created_by=refunded_by,
            )
        )
        db.flush()
        order = db.scalar(select(Order).where(Order.id == payment.order_id).with_for_update())
        if order is not None:
            net_received = _net_received(db, order.id)
            order.payment_status = (
                "refunded"
                if net_received <= ZERO and payment.refunded_amount > ZERO
                else payment_status(order.total_amount, net_received)
            )
        db.commit()
        db.refresh(refund)
        return refund
    except Exception:
        db.rollback()
        raise


def allocate_customer_advance(
    db: Session,
    *,
    advance_id: int,
    order_id: int,
    amount: Decimal,
    allocated_by: int | None = None,
) -> CustomerAdvanceAllocation:
    if amount <= ZERO:
        raise ValueError("Allocation amount must be positive")

    try:
        advance = db.scalar(
            select(CustomerAdvance).where(CustomerAdvance.id == advance_id).with_for_update()
        )
        order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
        if advance is None:
            raise ValueError("Customer advance not found")
        if order is None:
            raise ValueError("Order not found")
        if order.customer_id != advance.customer_id:
            raise ValueError("Advance and order must belong to the same customer")

        already_applied = _net_received(db, order.id)
        due = max(order.total_amount - already_applied, ZERO)
        if amount > advance.balance_amount:
            raise ValueError("Allocation exceeds the available advance balance")
        if amount > due:
            raise ValueError("Allocation exceeds the order amount due")

        allocation = CustomerAdvanceAllocation(
            advance_id=advance.id,
            order_id=order.id,
            amount=amount,
            allocated_by=allocated_by,
        )
        db.add(allocation)
        advance.balance_amount -= amount
        order.payment_status = payment_status(order.total_amount, already_applied + amount)
        db.commit()
        db.refresh(allocation)
        return allocation
    except Exception:
        db.rollback()
        raise


def refund_customer_advance(
    db: Session,
    *,
    advance_id: int,
    amount: Decimal,
    reason: str,
    refunded_by: int | None = None,
) -> CustomerAdvanceRefund:
    if amount <= ZERO:
        raise ValueError("Refund amount must be positive")
    if not reason.strip():
        raise ValueError("Refund reason is required")

    try:
        advance = db.scalar(
            select(CustomerAdvance).where(CustomerAdvance.id == advance_id).with_for_update()
        )
        if advance is None:
            raise ValueError("Customer advance not found")
        if amount > advance.balance_amount:
            raise ValueError("Refund exceeds the available advance balance")

        refund = CustomerAdvanceRefund(
            advance_id=advance.id,
            amount=amount,
            reason=reason.strip(),
            refunded_by=refunded_by,
        )
        db.add(refund)
        advance.balance_amount -= amount
        db.flush()
        db.add(
            FinanceTransaction(
                direction="expense",
                amount=amount,
                category="customer_advance_refund",
                source_type="customer_advance_refund",
                source_id=str(refund.id),
                description=reason.strip(),
                created_by=refunded_by,
            )
        )
        db.commit()
        db.refresh(refund)
        return refund
    except Exception:
        db.rollback()
        raise


def _net_received(db: Session, order_id: int) -> Decimal:
    payments = db.scalar(
        select(
            func.coalesce(
                func.sum(OrderPayment.amount - OrderPayment.refunded_amount), ZERO
            )
        ).where(OrderPayment.order_id == order_id)
    ) or ZERO
    advances = db.scalar(
        select(func.coalesce(func.sum(CustomerAdvance.original_amount), ZERO))
        .join(OrderPayment, CustomerAdvance.source_order_payment_id == OrderPayment.id)
        .where(OrderPayment.order_id == order_id)
    ) or ZERO
    allocations = db.scalar(
        select(func.coalesce(func.sum(CustomerAdvanceAllocation.amount), ZERO)).where(
            CustomerAdvanceAllocation.order_id == order_id
        )
    ) or ZERO
    return net_order_funds(payments, advances, allocations)
