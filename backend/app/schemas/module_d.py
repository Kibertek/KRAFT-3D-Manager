from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ProductionJobCreate(BaseModel):
    responsible_user_id: int | None = None
    planned_start_at: datetime | None = None
    planned_end_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=4000)


class ProductionJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    status: str
    responsible_user_id: int | None
    created_by: int | None
    planned_start_at: datetime | None
    planned_end_at: datetime | None
    notes: str | None
    created_at: datetime
    updated_at: datetime


class ProductionEmployeeResponse(BaseModel):
    id: int
    display_name: str


class ProductionJobUpdate(BaseModel):
    status: str | None = None
    responsible_user_id: int | None = None
    reason: str | None = Field(default=None, max_length=500)


class ProductionResponsibleHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    production_job_id: int
    previous_user_id: int | None
    new_user_id: int | None
    changed_by: int | None
    reason: str | None
    changed_at: datetime


class ProductionPrinterCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class ProductionPrinterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    is_active: bool
    created_at: datetime


class ProductionSessionStart(BaseModel):
    order_item_id: int
    printer_id: int
    operator_user_id: int
    estimated_minutes: int | None = Field(default=None, gt=0)


class SessionMaterialInput(BaseModel):
    material_name: str = Field(min_length=1, max_length=160)
    consumed_grams: Decimal = Field(gt=0, max_digits=12, decimal_places=3)


class ProductionSessionFinish(BaseModel):
    actual_minutes: int = Field(gt=0)
    produced_quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=3)
    materials: list[SessionMaterialInput] = Field(min_length=1)


class ProductionSessionFail(BaseModel):
    failure_reason: str = Field(min_length=1, max_length=2000)
    actual_minutes: int | None = Field(default=None, gt=0)
    materials: list[SessionMaterialInput] = Field(default_factory=list)


class ProductionSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    production_batch_id: int
    printer_id: int
    operator_user_id: int
    status: str
    estimated_minutes: int | None
    actual_minutes: int | None
    produced_quantity: Decimal | None
    started_at: datetime
    ended_at: datetime | None
    failure_reason: str | None
