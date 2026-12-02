from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class OrderPaymentCreate(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    method: str = Field(min_length=1, max_length=32)
    external_reference: str | None = Field(default=None, max_length=160)
    note: str | None = None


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
