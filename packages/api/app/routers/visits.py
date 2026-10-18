# packages/api/app/routers/visits.py

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import log_action
from app.auth.dependencies import CurrentUser
from shared.database import get_db
from shared.models import Patient, Visit
from shared.schemas import VisitCreate, VisitRead, VisitUpdate

router = APIRouter(prefix="/patients/{patient_id}/visits", tags=["visits"])


async def _get_patient_or_404(
    patient_id: uuid.UUID, db: AsyncSession
) -> Patient:
    patient = await db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found"
        )
    return patient


async def _get_visit_or_404(
    patient_id: uuid.UUID, visit_id: uuid.UUID, db: AsyncSession
) -> Visit:
    visit = await db.get(Visit, visit_id)
    # Ensure the visit exists AND belongs to the patient in the URL.
    if visit is None or visit.patient_id != patient_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Visit not found"
        )
    return visit


@router.get("", response_model=list[VisitRead])
async def list_visits(
    patient_id: uuid.UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> list[Visit]:
    await _get_patient_or_404(patient_id, db)
    result = await db.execute(
        select(Visit)
        .where(Visit.patient_id == patient_id)
        .order_by(Visit.created_at.desc())
    )
    return list(result.scalars().all())


@router.get("/{visit_id}", response_model=VisitRead)
async def get_visit(
    patient_id: uuid.UUID,
    visit_id: uuid.UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Visit:
    return await _get_visit_or_404(patient_id, visit_id, db)


@router.post("", response_model=VisitRead, status_code=status.HTTP_201_CREATED)
async def create_visit(
    patient_id: uuid.UUID,
    data: VisitCreate,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Visit:
    await _get_patient_or_404(patient_id, db)
    visit = Visit(
        patient_id=patient_id,
        clinician_id=current_user.id,  # the logged-in clinician
        date=data.date,
        notes=data.notes,
    )
    db.add(visit)
    await db.flush()
    await log_action(
        db,
        user_id=current_user.id,
        action="create",
        entity_type="visit",
        entity_id=str(visit.id),
    )
    await db.commit()
    await db.refresh(visit)
    return visit


@router.patch("/{visit_id}", response_model=VisitRead)
async def update_visit(
    patient_id: uuid.UUID,
    visit_id: uuid.UUID,
    data: VisitUpdate,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Visit:
    visit = await _get_visit_or_404(patient_id, visit_id, db)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(visit, field, value)
    await log_action(
        db,
        user_id=current_user.id,
        action="update",
        entity_type="visit",
        entity_id=str(visit.id),
    )
    await db.commit()
    await db.refresh(visit)
    return visit


@router.delete("/{visit_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_visit(
    patient_id: uuid.UUID,
    visit_id: uuid.UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> None:
    visit = await _get_visit_or_404(patient_id, visit_id, db)
    visit_id_str = str(visit.id)
    await db.delete(visit)
    await log_action(
        db,
        user_id=current_user.id,
        action="delete",
        entity_type="visit",
        entity_id=visit_id_str,
    )
    await db.commit()
