from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import Order, ProductionJob, User
from app.schemas.module_d import (
    ProductionEmployeeResponse,\n    ProductionJobCreate,\n    ProductionJobResponse,\n)

router = APIRouter(prefix="/production", tags=["production"])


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
    try:
        db.commit()
        db.refresh(job)
        return job
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="Order already has a production job") from error
