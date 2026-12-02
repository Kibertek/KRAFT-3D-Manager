from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    func,
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


MONEY = Numeric(12, 2)
QUANTITY = Numeric(12, 3)


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft','new','accepted_for_work','waiting_for_production',"
            "'in_production','ready_for_pickup','partially_issued','completed','canceled','archived')",
            name="ck_orders_status",
        ),
        CheckConstraint(
            "payment_status IN ('unpaid','partially_paid','paid','overpaid','refunded')",
            name="ck_orders_payment_status",
        ),
        CheckConstraint("total_amount >= 0", name="ck_orders_total_nonnegative"),
        Index("ix_orders_customer_created", "customer_id", "created_at"),
        Index("ix_orders_status_due", "status", "due_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_number: Mapped[str] = mapped_column(String(40), unique=True)
    customer_id: Mapped[int | None] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="draft", server_default="draft")
    payment_status: Mapped[str] = mapped_column(
        String(24), default="unpaid", server_default="unpaid"
    )
    total_amount: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"), server_default="0")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    planned_production_end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_items_quantity_positive"),
        CheckConstraint("unit_price >= 0", name="ck_order_items_price_nonnegative"),
        CheckConstraint("line_total >= 0", name="ck_order_items_total_nonnegative"),
        Index("ix_order_items_order", "order_id", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"))
    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), index=True
    )
    sku_snapshot: Mapped[str | None] = mapped_column(String(80))
    name_snapshot: Mapped[str] = mapped_column(String(240))
    unit_snapshot: Mapped[str] = mapped_column(String(24), default="шт", server_default="шт")
    quantity: Mapped[Decimal] = mapped_column(QUANTITY)
    unit_price: Mapped[Decimal] = mapped_column(MONEY)
    line_total: Mapped[Decimal] = mapped_column(MONEY)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class OrderPayment(Base):
    __tablename__ = "order_payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_order_payments_amount_positive"),
        CheckConstraint("refunded_amount >= 0 AND refunded_amount <= amount",
                        name="ck_order_payments_refunded_range"),
        Index("ix_order_payments_order_created", "order_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"))
    amount: Mapped[Decimal] = mapped_column(MONEY)
    refunded_amount: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"), server_default="0")
    method: Mapped[str] = mapped_column(String(32))
    external_reference: Mapped[str | None] = mapped_column(String(160))
    note: Mapped[str | None] = mapped_column(Text)
    received_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CustomerAdvance(Base):
    __tablename__ = "customer_advances"
    __table_args__ = (
        CheckConstraint("original_amount > 0", name="ck_customer_advances_original_positive"),
        CheckConstraint("balance_amount >= 0 AND balance_amount <= original_amount",
                        name="ck_customer_advances_balance_range"),
        Index("ix_customer_advances_customer_created", "customer_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"))
    original_amount: Mapped[Decimal] = mapped_column(MONEY)
    balance_amount: Mapped[Decimal] = mapped_column(MONEY)
    source_order_payment_id: Mapped[int | None] = mapped_column(
        ForeignKey("order_payments.id", ondelete="RESTRICT"), unique=True
    )
    note: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CustomerAdvanceAllocation(Base):
    __tablename__ = "customer_advance_allocations"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_customer_advance_allocations_amount_positive"),
        Index("ix_advance_allocations_order", "order_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    advance_id: Mapped[int] = mapped_column(ForeignKey("customer_advances.id", ondelete="RESTRICT"))
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"))
    amount: Mapped[Decimal] = mapped_column(MONEY)
    allocated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OrderPaymentRefund(Base):
    __tablename__ = "order_payment_refunds"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_order_payment_refunds_amount_positive"),
        Index("ix_order_payment_refunds_payment", "order_payment_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_payment_id: Mapped[int] = mapped_column(
        ForeignKey("order_payments.id", ondelete="RESTRICT")
    )
    amount: Mapped[Decimal] = mapped_column(MONEY)
    reason: Mapped[str] = mapped_column(Text)
    refunded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CustomerAdvanceRefund(Base):
    __tablename__ = "customer_advance_refunds"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_customer_advance_refunds_amount_positive"),
        Index("ix_customer_advance_refunds_advance", "advance_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    advance_id: Mapped[int] = mapped_column(ForeignKey("customer_advances.id", ondelete="RESTRICT"))
    amount: Mapped[Decimal] = mapped_column(MONEY)
    reason: Mapped[str] = mapped_column(Text)
    refunded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FinanceTransaction(Base):
    __tablename__ = "finance_transactions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_finance_transactions_amount_positive"),
        CheckConstraint("direction IN ('income','expense')", name="ck_finance_transactions_direction"),
        Index("ix_finance_transactions_created", "created_at"),
        Index("ix_finance_transactions_source", "source_type", "source_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    direction: Mapped[str] = mapped_column(String(16))
    amount: Mapped[Decimal] = mapped_column(MONEY)
    category: Mapped[str] = mapped_column(String(80))
    source_type: Mapped[str] = mapped_column(String(40))
    source_id: Mapped[str] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
