from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    phone: str | None
    email: str | None
    is_active: bool


class OrderItemCreate(BaseModel):
    product_id: int | None = None
    sku_snapshot: str | None = Field(default=None, max_length=80)
    name_snapshot: str | None = Field(default=None, min_length=1, max_length=240)
    unit_snapshot: str = Field(default="шт", min_length=1, max_length=24)
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=3)
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)


class OrderCreate(BaseModel):
    order_number: str = Field(min_length=1, max_length=40)
    customer_id: int | None = None
    status: str = Field(default="draft", pattern="^(draft|new)$")
    due_at: datetime | None = None
    planned_production_end_at: datetime | None = None
    notes: str | None = None
    items: list[OrderItemCreate] = Field(min_length=1)


class OrderUpdate(BaseModel):
    customer_id: int | None = None
    status: str | None = Field(
        default=None,
        pattern="^(draft|new|accepted_for_work|waiting_for_production|in_production|ready_for_pickup|partially_issued|completed|canceled|archived)$",
    )
    notes: str | None = None


class OrderItemUpdate(OrderItemCreate):
    item_id: int | None = None


class OrderItemsReplace(BaseModel):
    items: list[OrderItemUpdate] = Field(min_length=1)


class OrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    product_id: int | None
    sku_snapshot: str | None
    name_snapshot: str
    unit_snapshot: str
    quantity: Decimal
    unit_price: Decimal
    line_total: Decimal
    created_at: datetime
    updated_at: datetime


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_number: str
    customer_id: int | None
    status: str
    payment_status: str
    total_amount: Decimal
    due_at: datetime | None
    planned_production_end_at: datetime | None
    notes: str | None
    created_by: int | None
    created_at: datetime
    updated_at: datetime


class OrderDetailResponse(OrderResponse):
    items: list[OrderItemResponse]


class OrderPaymentCreate(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    method: str = Field(min_length=1, max_length=32)
    external_reference: str | None = Field(default=None, max_length=160)
    note: str | None = None


class OrderPaymentSummaryResponse(BaseModel):
    total_amount: Decimal
    applied_amount: Decimal
    amount_due: Decimal
    payment_status: str


class OrderPaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    amount: Decimal
    refunded_amount: Decimal
    method: str
    external_reference: str | None
    note: str | None
    received_by: int | None
    created_at: datetime


class RefundCreate(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    reason: str = Field(min_length=1, max_length=2000)


class PaymentRefundResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_payment_id: int
    amount: Decimal
    reason: str
    refunded_by: int | None
    created_at: datetime


class AdvanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: int
    original_amount: Decimal
    balance_amount: Decimal
    source_order_payment_id: int | None
    note: str | None
    created_by: int | None
    created_at: datetime


class AdvanceAllocationCreate(BaseModel):
    order_id: int
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class AdvanceAllocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    advance_id: int
    order_id: int
    amount: Decimal
    allocated_by: int | None
    created_at: datetime


class AdvanceRefundResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    advance_id: int
    amount: Decimal
    reason: str
    refunded_by: int | None
    created_at: datetime
