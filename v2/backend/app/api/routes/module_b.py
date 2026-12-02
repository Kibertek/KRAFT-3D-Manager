from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import (
    CustomerAdvance,
    CustomerAdvanceAllocation,
    CustomerAdvanceRefund,
    Order,
    OrderPayment,
    OrderPaymentRefund,
    User,
)
from app.schemas.module_b import (
    AdvanceAllocationCreate,
    AdvanceAllocationResponse,
    AdvanceRefundResponse,
    AdvanceResponse,
    OrderPaymentCreate,
    OrderPaymentResponse,
    PaymentRefundResponse,
    RefundCreate,
)
from app.services.module_b import (
    allocate_customer_advance,
    record_order_payment,
    refund_customer_advance,
    refund_order_payment,
)

router = APIRouter(prefix="/module-b", tags=["orders and payments"])


def _service_error(error: ValueError) -> HTTPException:
    message = str(error)
    code = status.HTTP_404_NOT_FOUND if "not found" in message.lower() else status.HTTP_409_CONFLICT
    return HTTPException(status_code=code, detail=message)


@router.get("/orders/{order_id}/payments", response_model=list[OrderPaymentResponse])
def list_order_payments(
    order_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrderPayment]:
    if db.get(Order, order_id) is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return list(
        db.scalars(
            select(OrderPayment)
            .where(OrderPayment.order_id == order_id)
            .order_by(OrderPayment.created_at, OrderPayment.id)
        )
    )


@router.post(
    "/orders/{order_id}/payments",
    response_model=OrderPaymentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_order_payment(
    order_id: int,
    payload: OrderPaymentCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderPayment:
    try:
        return record_order_payment(
            db,
            order_id=order_id,
            amount=payload.amount,
            method=payload.method,
            received_by=user.id,
            external_reference=payload.external_reference,
            note=payload.note,
        )
    except ValueError as error:
        raise _service_error(error) from error


@router.post(
    "/payments/{payment_id}/refund",
    response_model=PaymentRefundResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_payment_refund(
    payment_id: int,
    payload: RefundCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderPaymentRefund:
    try:
        return refund_order_payment(
            db,
            payment_id=payment_id,
            amount=payload.amount,
            reason=payload.reason,
            refunded_by=user.id,
        )
    except ValueError as error:
        raise _service_error(error) from error


@router.get("/customers/{customer_id}/advances", response_model=list[AdvanceResponse])
def list_customer_advances(
    customer_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CustomerAdvance]:
    return list(
        db.scalars(
            select(CustomerAdvance)
            .where(CustomerAdvance.customer_id == customer_id)
            .order_by(CustomerAdvance.created_at.desc(), CustomerAdvance.id.desc())
        )
    )


@router.post(
    "/advances/{advance_id}/allocations",
    response_model=AdvanceAllocationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_advance_allocation(
    advance_id: int,
    payload: AdvanceAllocationCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CustomerAdvanceAllocation:
    try:
        return allocate_customer_advance(
            db,
            advance_id=advance_id,
            order_id=payload.order_id,
            amount=payload.amount,
            allocated_by=user.id,
        )
    except ValueError as error:
        raise _service_error(error) from error


@router.post(
    "/advances/{advance_id}/refund",
    response_model=AdvanceRefundResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_advance_refund(
    advance_id: int,
    payload: RefundCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CustomerAdvanceRefund:
    try:
        return refund_customer_advance(
            db,
            advance_id=advance_id,
            amount=payload.amount,
            reason=payload.reason,
            refunded_by=user.id,
        )
    except ValueError as error:
        raise _service_error(error) from error
