from decimal import ROUND_HALF_UP, Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import (
    Customer,
    CustomerAdvance,
    CustomerAdvanceAllocation,
    CustomerAdvanceRefund,
    Order,
    OrderItem,
    OrderPayment,
    OrderPaymentRefund,
    Product,
    ProductionBatch,
    User,
)
from app.schemas.module_b import (
    AdvanceAllocationCreate,
    AdvanceAllocationResponse,
    AdvanceRefundResponse,
    AdvanceResponse,
    CustomerResponse,
    OrderCreate,
    OrderDetailResponse,
    OrderItemResponse,
    OrderItemsReplace,
    OrderPaymentCreate,
    OrderPaymentResponse,
    OrderPaymentSummaryResponse,
    OrderResponse,
    OrderUpdate,
    PaymentRefundResponse,
    RefundCreate,
)
from app.services.module_b import (
    allocate_customer_advance,
    order_payment_summary,
    record_order_payment,
    refresh_order_total,
    refund_customer_advance,
    refund_order_payment,
)

router = APIRouter(prefix="/module-b", tags=["orders and payments"])
CENT = Decimal("0.01")


@router.get("/customers", response_model=list[CustomerResponse])
def list_customers(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Customer]:
    statement = select(Customer).where(Customer.is_active.is_(True)).order_by(Customer.name, Customer.id)
    return list(db.scalars(statement))


def _service_error(error: ValueError) -> HTTPException:
    message = str(error)
    code = status.HTTP_404_NOT_FOUND if "not found" in message.lower() else status.HTTP_409_CONFLICT
    return HTTPException(status_code=code, detail=message)


@router.post("/orders", response_model=OrderDetailResponse, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderDetailResponse:
    if payload.customer_id is not None and db.get(Customer, payload.customer_id) is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    order = Order(
        order_number=payload.order_number.strip(),
        customer_id=payload.customer_id,
        status=payload.status,
        payment_status="unpaid",
        total_amount=Decimal("0.00"),
        due_at=payload.due_at,
        planned_production_end_at=payload.planned_production_end_at,
        notes=payload.notes,
        created_by=user.id,
    )
    if not order.order_number:
        raise HTTPException(status_code=422, detail="Order number is required")

    db.add(order)
    try:
        db.flush()
        item_rows: list[OrderItem] = []
        total = Decimal("0.00")
        for item in payload.items:
            product = db.get(Product, item.product_id) if item.product_id is not None else None
            if item.product_id is not None and product is None:
                raise HTTPException(status_code=404, detail="Product not found")
            name = product.name if product is not None else item.name_snapshot
            if not name or not name.strip():
                raise HTTPException(status_code=422, detail="Order item name is required")
            quantity = item.quantity
            unit_price = item.unit_price
            line_total = (quantity * unit_price).quantize(CENT, rounding=ROUND_HALF_UP)
            row = OrderItem(
                order_id=order.id,
                product_id=product.id if product is not None else None,
                sku_snapshot=product.sku if product is not None else item.sku_snapshot,
                name_snapshot=name.strip(),
                unit_snapshot=product.unit if product is not None else item.unit_snapshot.strip(),
                quantity=quantity,
                unit_price=unit_price,
                line_total=line_total,
            )
            item_rows.append(row)
            total += line_total
        db.add_all(item_rows)
        order.total_amount = total.quantize(CENT, rounding=ROUND_HALF_UP)
        db.commit()
        db.refresh(order)
        for row in item_rows:
            db.refresh(row)
        return OrderDetailResponse(
            **OrderResponse.model_validate(order).model_dump(),
            items=[OrderItemResponse.model_validate(row) for row in item_rows],
        )
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="Order number already exists") from error
    except Exception:
        db.rollback()
        raise


@router.get("/orders", response_model=list[OrderResponse])
def list_orders(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[Order]:
    return list(
        db.scalars(
            select(Order)
            .order_by(Order.created_at.desc(), Order.id.desc())
            .limit(limit)
            .offset(offset)
        )
    )


@router.get("/orders/{order_id}", response_model=OrderDetailResponse)
def get_order(
    order_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderDetailResponse:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    items = list(
        db.scalars(
            select(OrderItem).where(OrderItem.order_id == order_id).order_by(OrderItem.id)
        )
    )
    return OrderDetailResponse(
        **OrderResponse.model_validate(order).model_dump(),
        items=[OrderItemResponse.model_validate(item) for item in items],
    )


@router.patch("/orders/{order_id}", response_model=OrderDetailResponse)
def update_order(
    order_id: int,
    payload: OrderUpdate,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderDetailResponse:
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    changes = payload.model_dump(exclude_unset=True)
    if "status" in changes:
        if changes["status"] is None:
            raise HTTPException(status_code=422, detail="Order status cannot be null")
        order.status = changes["status"]
    if "customer_id" in changes:
        customer_id = changes["customer_id"]
        if customer_id is not None and db.get(Customer, customer_id) is None:
            raise HTTPException(status_code=404, detail="Customer not found")
        if customer_id != order.customer_id:
            has_payments = db.scalar(
                select(OrderPayment.id).where(OrderPayment.order_id == order_id).limit(1)
            )
            has_advance_allocations = db.scalar(
                select(CustomerAdvanceAllocation.id)
                .where(CustomerAdvanceAllocation.order_id == order_id)
                .limit(1)
            )
            if has_payments or has_advance_allocations:
                raise HTTPException(
                    status_code=409,
                    detail="Customer cannot be changed after payments or advance allocations exist",
                )
        order.customer_id = customer_id
    if "notes" in changes:
        order.notes = changes["notes"]

    db.commit()
    db.refresh(order)
    items = list(
        db.scalars(
            select(OrderItem).where(OrderItem.order_id == order_id).order_by(OrderItem.id)
        )
    )
    return OrderDetailResponse(
        **OrderResponse.model_validate(order).model_dump(),
        items=[OrderItemResponse.model_validate(item) for item in items],
    )


@router.put("/orders/{order_id}/items", response_model=OrderDetailResponse)
def replace_order_items(
    order_id: int,
    payload: OrderItemsReplace,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderDetailResponse:
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    existing_items = list(
        db.scalars(select(OrderItem).where(OrderItem.order_id == order_id).order_by(OrderItem.id))
    )
    existing_by_id = {item.id: item for item in existing_items}
    requested_ids = [item.item_id for item in payload.items if item.item_id is not None]
    if len(requested_ids) != len(set(requested_ids)):
        raise HTTPException(status_code=422, detail="Order item appears more than once")
    if any(item_id not in existing_by_id for item_id in requested_ids):
        raise HTTPException(status_code=422, detail="Order item does not belong to this order")

    retained_ids = set(requested_ids)
    removed_items = [item for item in existing_items if item.id not in retained_ids]
    protected_item_ids = set(
        db.scalars(
            select(ProductionBatch.order_item_id).where(
                ProductionBatch.order_item_id.in_([item.id for item in existing_items])
            )
        )
    ) if existing_items else set()
    if any(item.id in protected_item_ids for item in removed_items):
        raise HTTPException(status_code=409, detail="An item linked to production cannot be removed")

    try:
        for item_data in payload.items:
            product = db.get(Product, item_data.product_id) if item_data.product_id is not None else None
            if item_data.product_id is not None and product is None:
                raise HTTPException(status_code=404, detail="Product not found")
            name = product.name if product is not None else item_data.name_snapshot
            unit = product.unit if product is not None else item_data.unit_snapshot.strip()
            if not name or not name.strip() or not unit:
                raise HTTPException(status_code=422, detail="Order item name and unit are required")

            row = existing_by_id.get(item_data.item_id) if item_data.item_id is not None else None
            if row is not None and row.id in protected_item_ids:
                if (
                    row.name_snapshot != name.strip()
                    or row.quantity != item_data.quantity
                    or row.unit_snapshot != unit
                    or row.product_id != (product.id if product is not None else None)
                ):
                    raise HTTPException(status_code=409, detail="Name, product, unit and quantity cannot change after production is planned")
            else:
                if row is None:
                    row = OrderItem(order_id=order.id)
                    db.add(row)
                row.product_id = product.id if product is not None else None
                row.sku_snapshot = product.sku if product is not None else item_data.sku_snapshot
                row.name_snapshot = name.strip()
                row.unit_snapshot = unit
                row.quantity = item_data.quantity
            row.unit_price = item_data.unit_price
            row.line_total = (item_data.quantity * item_data.unit_price).quantize(CENT, rounding=ROUND_HALF_UP)

        for item in removed_items:
            db.delete(item)
        db.flush()
        updated_order = refresh_order_total(db, order.id)
        items = list(
            db.scalars(select(OrderItem).where(OrderItem.order_id == order.id).order_by(OrderItem.id))
        )
        return OrderDetailResponse(
            **OrderResponse.model_validate(updated_order).model_dump(),
            items=[OrderItemResponse.model_validate(item) for item in items],
        )
    except HTTPException:
        db.rollback()
        raise
    except ValueError as error:
        db.rollback()
        raise _service_error(error) from error
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="Order items conflict with existing production data") from error
    except Exception:
        db.rollback()
        raise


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


@router.get(
    "/orders/{order_id}/payment-summary",
    response_model=OrderPaymentSummaryResponse,
)
def get_order_payment_summary(
    order_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Decimal | str]:
    try:
        return order_payment_summary(db, order_id)
    except ValueError as error:
        raise _service_error(error) from error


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
    if db.get(Customer, customer_id) is None:
        raise HTTPException(status_code=404, detail="Customer not found")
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
