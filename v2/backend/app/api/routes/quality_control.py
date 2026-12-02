from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import (
    ProductionBatch,
    ProductionJob,
    ProductionQualityInspection,
    ProductionSession,
    User,
)
from app.schemas.module_d import QualityControlInspectionCreate, QualityControlQueueItem

router = APIRouter(prefix="/production", tags=["production-quality-control"])


@router.get(
    "/jobs/{job_id}/quality-control",
    response_model=list[QualityControlQueueItem],
)
def list_quality_control_queue(
    job_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    if db.get(ProductionJob, job_id) is None:
        raise HTTPException(status_code=404, detail="Production job not found")

    rows = db.execute(
        select(ProductionSession, ProductionBatch, ProductionQualityInspection)
        .join(ProductionBatch, ProductionBatch.id == ProductionSession.production_batch_id)
        .outerjoin(
            ProductionQualityInspection,
            ProductionQualityInspection.production_session_id == ProductionSession.id,
        )
        .where(
            ProductionBatch.production_job_id == job_id,
            ProductionSession.status == "completed",
            ProductionSession.produced_quantity.is_not(None),
        )
        .order_by(ProductionSession.ended_at, ProductionSession.id)
    ).all()

    return [
        {
            "session_id": session.id,
            "production_batch_id": batch.id,
            "product_name": batch.product_name_snapshot,
            "produced_quantity": session.produced_quantity,
            "operator_user_id": session.operator_user_id,
            "accepted_quantity": inspection.accepted_quantity if inspection else None,
            "rejected_quantity": inspection.rejected_quantity if inspection else None,
            "controller_user_id": inspection.controller_user_id if inspection else None,
            "note": inspection.note if inspection else None,
            "inspected_at": inspection.inspected_at if inspection else None,
        }
        for session, batch, inspection in rows
    ]


@router.post(
    "/sessions/{session_id}/quality-control",
    response_model=QualityControlQueueItem,
)
def inspect_print_session(
    session_id: int,
    payload: QualityControlInspectionCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    session = db.scalar(
        select(ProductionSession)
        .where(ProductionSession.id == session_id)
        .with_for_update()
    )
    if session is None:
        raise HTTPException(status_code=404, detail="Print session not found")
    if session.status != "completed" or session.produced_quantity is None:
        raise HTTPException(status_code=409, detail="Only completed sessions with recorded output can be inspected")
    if session.operator_user_id == user.id:
        raise HTTPException(status_code=403, detail="Print operator cannot inspect their own session")

    existing = db.scalar(
        select(ProductionQualityInspection)
        .where(ProductionQualityInspection.production_session_id == session.id)
        .with_for_update()
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="This print session has already been inspected")

    inspected_quantity = payload.accepted_quantity + payload.rejected_quantity
    if inspected_quantity != session.produced_quantity:
        raise HTTPException(
            status_code=422,
            detail="Accepted and rejected quantities must equal the recorded output",
        )

    batch = db.get(ProductionBatch, session.production_batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Production batch not found")
    job = db.scalar(
        select(ProductionJob)
        .where(ProductionJob.id == batch.production_job_id)
        .with_for_update()
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Production job not found")
    if job.status in {"completed", "canceled"}:
        raise HTTPException(status_code=409, detail="Closed production jobs cannot be inspected")

    inspection = ProductionQualityInspection(
        production_session_id=session.id,
        controller_user_id=user.id,
        accepted_quantity=payload.accepted_quantity,
        rejected_quantity=payload.rejected_quantity,
        note=payload.note.strip() if payload.note and payload.note.strip() else None,
        inspected_at=datetime.now(UTC),
    )
    db.add(inspection)
    if job.status == "in_production":
        job.status = "quality_control"
    db.commit()
    db.refresh(inspection)

    return {
        "session_id": session.id,
        "production_batch_id": batch.id,
        "product_name": batch.product_name_snapshot,
        "produced_quantity": session.produced_quantity,
        "operator_user_id": session.operator_user_id,
        "accepted_quantity": inspection.accepted_quantity,
        "rejected_quantity": inspection.rejected_quantity,
        "controller_user_id": inspection.controller_user_id,
        "note": inspection.note,
        "inspected_at": inspection.inspected_at,
    }
