from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import Order, ProductionJob, ProductionJobResponsibleHistory, User
from app.schemas.module_d import (
    ProductionEmployeeResponse,
    ProductionJobCreate,
    ProductionJobResponse,
    ProductionJobResponsibleHistoryResponse,
    ProductionJobUpdate,
)

router = APIRouter(prefix="/production", tags=["production"])


STATUS_TRANSITIONS = {
    "planned": {"waiting_for_material", "ready", "canceled"},
    "waiting_for_material": {"ready", "canceled"},
    "ready": {"in_production", "canceled"},
    "in_production": {"ready", "quality_control", "canceled"},
    "quality_control": {"in_production", "completed", "canceled"},
    "completed": set(),
    "canceled": set(),
}


@router.get(
    "/jobs/{job_id}/responsible-history",
    response_model=list[ProductionJobResponsibleHistoryResponse],
)
def get_responsible_history(
    job_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProductionJobResponsibleHistory]:
    if db.get(ProductionJob, job_id) is None:
        raise HTTPException(status_code=404, detail="Production job not found")
    return list(
        db.scalars(
            select(ProductionJobResponsibleHistory)
            .where(ProductionJobResponsibleHistory.production_job_id == job_id)
            .order_by(ProductionJobResponsibleHistory.changed_at, ProductionJobResponsibleHistory.id)
        )
    )


@router.patch("/jobs/{job_id}", response_model=ProductionJobResponse)
def update_production_job(
    job_id: int,
    payload: ProductionJobUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductionJob:
    job = db.scalar(select(ProductionJob).where(ProductionJob.id == job_id).with_for_update())
    if job is None:
        raise HTTPException(status_code=404, detail="Production job not found")

    changed = False
    if "status" in payload.model_fields_set:
        if payload.status is None or payload.status not in STATUS_TRANSITIONS:
            raise HTTPException(status_code=422, detail="Invalid production status")
        if payload.status != job.status:
            if payload.status not in STATUS_TRANSITIONS[job.status]:
                raise HTTPException(
                    status_code=409,
                    detail=f"Production status cannot change from {job.status} to {payload.status}",
                )
            job.status = payload.status
            changed = True

    if "responsible_user_id" in payload.model_fields_set:
        next_user_id = payload.responsible_user_id
        if next_user_id is not None:
            responsible = db.get(User, next_user_id)
            if responsible is None or not responsible.is_active:
                raise HTTPException(status_code=404, detail="Active responsible employee not found")
        if next_user_id != job.responsible_user_id:
            db.add(
                ProductionJobResponsibleHistory(
                    production_job_id=job.id,
                    previous_user_id=job.responsible_user_id,
                    new_user_id=next_user_id,
                    changed_by=user.id,
                    reason=payload.reason,
                )
            )
            job.responsible_user_id = next_user_id
            changed = True

    if not changed:
        raise HTTPException(status_code=422, detail="No production job changes supplied")

    order = db.get(Order, job.order_id)
    if order is not None:
        if job.status in {"in_production", "quality_control"}:
            order.status = "in_production"
        elif job.status == "completed":
            order.status = "ready_for_pickup"

    db.commit()
    db.refresh(job)
    return job


@router.get("/employees", response_model=list[ProductionEmployeeResponse])
def list_production_employees(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[User]:
    return list(
        db.scalars(
            select(User).where(User.is_active.is_(True)).order_by(User.display_name, User.id)
        )
    )


@router.get(
    "/orders/{order_id}/job",
    response_model=ProductionJobResponse,
)
def get_order_production_job(
    order_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductionJob:
    if db.get(Order, order_id) is None:
        raise HTTPException(status_code=404, detail="Order not found")
    job = db.scalar(select(ProductionJob).where(ProductionJob.order_id == order_id))
    if job is None:
        raise HTTPException(status_code=404, detail="Production job not found")
    return job


@router.post(
    "/orders/{order_id}/job",
    response_model=ProductionJobResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_order_production_job(
    order_id: int,
    payload: ProductionJobCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductionJob:
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    existing = db.scalar(select(ProductionJob).where(ProductionJob.order_id == order_id))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Order already has a production job")

    if order.status not in {"new", "accepted_for_work", "waiting_for_production"}:
        raise HTTPException(
            status_code=409,
            detail="Order must be new or accepted for work before production is created",
        )

    if payload.responsible_user_id is not None:
        responsible = db.get(User, payload.responsible_user_id)
        if responsible is None or not responsible.is_active:
            raise HTTPException(status_code=404, detail="Active responsible employee not found")

    if (
        payload.planned_start_at is not None
        and payload.planned_end_at is not None
        and payload.planned_end_at < payload.planned_start_at
    ):
        raise HTTPException(status_code=422, detail="Planned end must be after planned start")

    job = ProductionJob(
        order_id=order.id,
        status="planned",
        responsible_user_id=payload.responsible_user_id,
        created_by=user.id,
        planned_start_at=payload.planned_start_at,
        planned_end_at=payload.planned_end_at,
        notes=payload.notes,
    )
    order.status = "waiting_for_production"
    db.add(job)
    db.flush()
    if payload.responsible_user_id is not None:
        db.add(
            ProductionJobResponsibleHistory(
                production_job_id=job.id,
                previous_user_id=None,
                new_user_id=payload.responsible_user_id,
                changed_by=user.id,
                reason="Назначен при создании задания",
            )
        )
    try:
        db.commit()
        db.refresh(job)
        return job
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="Order already has a production job") from error
