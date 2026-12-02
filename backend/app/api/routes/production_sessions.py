from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import (
    Order,
    OrderItem,
    ProductionBatch,
    ProductionJob,
    ProductionPrinter,
    ProductionSession,
    ProductionSessionMaterial,
    User,
)
from app.schemas.module_d import (
    ProductionPrinterCreate,
    ProductionPrinterResponse,
    ProductionSessionFail,
    ProductionSessionFinish,
    ProductionSessionResponse,
    ProductionSessionStart,
)

router = APIRouter(prefix="/production", tags=["production-sessions"])


@router.get("/printers", response_model=list[ProductionPrinterResponse])
def list_printers(
    _user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[ProductionPrinter]:
    return list(db.scalars(select(ProductionPrinter).where(
        ProductionPrinter.is_active.is_(True)
    ).order_by(ProductionPrinter.name)))


@router.post(
    "/printers",
    response_model=ProductionPrinterResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_printer(
    payload: ProductionPrinterCreate,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductionPrinter:
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Printer name is required")
    printer = ProductionPrinter(name=name)
    db.add(printer)
    try:
        db.commit()
        db.refresh(printer)
        return printer
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="Printer with this name already exists") from error


@router.get("/jobs/{job_id}/sessions", response_model=list[ProductionSessionResponse])
def list_job_sessions(
    job_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProductionSession]:
    if db.get(ProductionJob, job_id) is None:
        raise HTTPException(status_code=404, detail="Production job not found")
    return list(db.scalars(
        select(ProductionSession)
        .join(ProductionBatch, ProductionBatch.id == ProductionSession.production_batch_id)
        .where(ProductionBatch.production_job_id == job_id)
        .order_by(ProductionSession.started_at.desc(), ProductionSession.id.desc())
    ))


@router.post(
    "/jobs/{job_id}/sessions",
    response_model=ProductionSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def start_print_session(
    job_id: int,
    payload: ProductionSessionStart,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductionSession:
    job = db.scalar(select(ProductionJob).where(
        ProductionJob.id == job_id
    ).with_for_update())
    if job is None:
        raise HTTPException(status_code=404, detail="Production job not found")
    if job.status not in {"ready", "in_production"}:
        raise HTTPException(status_code=409, detail="Production job must be ready to start printing")

    order = db.get(Order, job.order_id)
    item = db.get(OrderItem, payload.order_item_id)
    if item is None or order is None or item.order_id != order.id:
        raise HTTPException(status_code=404, detail="Order item does not belong to this production job")

    printer = db.get(ProductionPrinter, payload.printer_id)
    if printer is None or not printer.is_active:
        raise HTTPException(status_code=404, detail="Active printer not found")
    operator = db.get(User, payload.operator_user_id)
    if operator is None or not operator.is_active:
        raise HTTPException(status_code=404, detail="Active print operator not found")

    batch = db.scalar(select(ProductionBatch).where(
        ProductionBatch.production_job_id == job.id,
        ProductionBatch.order_item_id == item.id,
    ).with_for_update())
    if batch is None:
        batch = ProductionBatch(
            production_job_id=job.id,
            order_item_id=item.id,
            product_name_snapshot=item.name_snapshot,
            planned_quantity=item.quantity,
        )
        db.add(batch)
        db.flush()

    session = ProductionSession(
        production_batch_id=batch.id,
        printer_id=printer.id,
        operator_user_id=operator.id,
        estimated_minutes=payload.estimated_minutes,
        created_by=user.id,
    )
    db.add(session)
    job.status = "in_production"
    if order is not None:
        order.status = "in_production"
    db.commit()
    db.refresh(session)
    return session


@router.post("/sessions/{session_id}/finish", response_model=ProductionSessionResponse)
def finish_print_session(
    session_id: int,
    payload: ProductionSessionFinish,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductionSession:
    session = db.scalar(select(ProductionSession).where(
        ProductionSession.id == session_id
    ).with_for_update())
    if session is None:
        raise HTTPException(status_code=404, detail="Print session not found")
    if session.status != "printing":
        raise HTTPException(status_code=409, detail="Only active print sessions can be finished")

    material_rows = [
        (material.material_name.strip(), material.consumed_grams)
        for material in payload.materials
    ]
    if any(not name for name, _grams in material_rows):
        raise HTTPException(status_code=422, detail="Material name is required")

    session.status = "completed"
    session.actual_minutes = payload.actual_minutes
    session.produced_quantity = payload.produced_quantity
    session.ended_at = datetime.now(UTC)
    for name, consumed_grams in material_rows:
        db.add(ProductionSessionMaterial(
            production_session_id=session.id,
            material_name=name,
            consumed_grams=consumed_grams,
        ))
    db.commit()
    db.refresh(session)
    return session


@router.post("/sessions/{session_id}/fail", response_model=ProductionSessionResponse)
def fail_print_session(
    session_id: int,
    payload: ProductionSessionFail,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductionSession:
    session = db.scalar(select(ProductionSession).where(
        ProductionSession.id == session_id
    ).with_for_update())
    if session is None:
        raise HTTPException(status_code=404, detail="Print session not found")
    if session.status != "printing":
        raise HTTPException(status_code=409, detail="Only active print sessions can be marked failed")
    reason = payload.failure_reason.strip()
    if not reason:
        raise HTTPException(status_code=422, detail="Failure reason is required")
    material_rows = [
        (material.material_name.strip(), material.consumed_grams)
        for material in payload.materials
    ]
    if any(not name for name, _grams in material_rows):
        raise HTTPException(status_code=422, detail="Material name is required")

    session.status = "failed"
    session.failure_reason = reason
    session.actual_minutes = payload.actual_minutes
    session.ended_at = datetime.now(UTC)
    for name, consumed_grams in material_rows:
        db.add(ProductionSessionMaterial(
            production_session_id=session.id,
            material_name=name,
            consumed_grams=consumed_grams,
        ))
    db.commit()
    db.refresh(session)
    return session
