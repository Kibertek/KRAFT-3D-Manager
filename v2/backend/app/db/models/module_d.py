from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ProductionJob(Base):
    __tablename__ = "production_jobs"
    __table_args__ = (
        UniqueConstraint("order_id", name="uq_production_jobs_order"),
        CheckConstraint(
            "status IN ('planned','waiting_for_material','ready','in_production',"
            "'quality_control','completed','canceled')",
            name="ck_production_jobs_status",
        ),
        Index("ix_production_jobs_status_created", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(32), default="planned", server_default="planned")
    responsible_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    planned_start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    planned_end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ProductionJobResponsibleHistory(Base):
    __tablename__ = "production_job_responsible_history"
    __table_args__ = (Index("ix_prod_job_resp_history_job_changed", "production_job_id", "changed_at"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    production_job_id: Mapped[int] = mapped_column(
        ForeignKey("production_jobs.id", ondelete="RESTRICT"), index=True
    )
    previous_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    new_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    changed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reason: Mapped[str | None] = mapped_column(String(500))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ProductionPrinter(Base):
    __tablename__ = "production_printers"
    __table_args__ = (UniqueConstraint("name", name="uq_production_printers_name"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    is_active: Mapped[bool] = mapped_column(default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ProductionBatch(Base):
    __tablename__ = "production_batches"
    __table_args__ = (
        UniqueConstraint("production_job_id", "order_item_id", name="uq_production_batch_job_item"),
        CheckConstraint("planned_quantity > 0", name="ck_production_batch_quantity_positive"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    production_job_id: Mapped[int] = mapped_column(
        ForeignKey("production_jobs.id", ondelete="RESTRICT"), index=True
    )
    order_item_id: Mapped[int] = mapped_column(ForeignKey("order_items.id", ondelete="RESTRICT"))
    product_name_snapshot: Mapped[str] = mapped_column(String(240))
    planned_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ProductionSession(Base):
    __tablename__ = "production_sessions"
    __table_args__ = (
        CheckConstraint("status IN ('printing','completed','failed')", name="ck_production_session_status"),
        CheckConstraint("estimated_minutes IS NULL OR estimated_minutes > 0", name="ck_production_session_estimate_positive"),
        CheckConstraint("actual_minutes IS NULL OR actual_minutes > 0", name="ck_production_session_actual_positive"),
        CheckConstraint("produced_quantity IS NULL OR produced_quantity > 0", name="ck_production_session_quantity_positive"),
        Index("ix_production_sessions_batch_started", "production_batch_id", "started_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    production_batch_id: Mapped[int] = mapped_column(
        ForeignKey("production_batches.id", ondelete="RESTRICT"), index=True
    )
    printer_id: Mapped[int] = mapped_column(ForeignKey("production_printers.id", ondelete="RESTRICT"))
    operator_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(20), default="printing", server_default="printing")
    estimated_minutes: Mapped[int | None] = mapped_column()
    actual_minutes: Mapped[int | None] = mapped_column()
    produced_quantity: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failure_reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class ProductionSessionMaterial(Base):
    __tablename__ = "production_session_materials"
    __table_args__ = (
        CheckConstraint("consumed_grams > 0", name="ck_production_session_material_grams_positive"),
        Index("ix_production_session_materials_session", "production_session_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    production_session_id: Mapped[int] = mapped_column(
        ForeignKey("production_sessions.id", ondelete="RESTRICT")
    )
    material_name: Mapped[str] = mapped_column(String(160))
    consumed_grams: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class ProductionQualityInspection(Base):
    __tablename__ = "production_quality_inspections"
    __table_args__ = (
        UniqueConstraint("production_session_id", name="uq_quality_inspection_session"),
        CheckConstraint(
            "accepted_quantity >= 0 AND rejected_quantity >= 0 "
            "AND accepted_quantity + rejected_quantity > 0",
            name="ck_quality_inspection_quantities",
        ),
        Index("ix_quality_inspections_controller_inspected", "controller_user_id", "inspected_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    production_session_id: Mapped[int] = mapped_column(
        ForeignKey("production_sessions.id", ondelete="RESTRICT")
    )
    controller_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    accepted_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    rejected_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    note: Mapped[str | None] = mapped_column(Text)
    inspected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
