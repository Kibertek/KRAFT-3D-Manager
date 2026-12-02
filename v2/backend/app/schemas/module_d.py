from datetime import datetime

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
