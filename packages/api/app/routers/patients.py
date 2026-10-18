# packages/api/app/routers/patients.py

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import log_action
from app.auth.dependencies import CurrentUser
from shared.database import get_db
from shared.models import Patient
from shared.schemas import PatientCreate, PatientRead, PatientUpdate

router = APIRouter(prefix="/patients", tags=["patients"])

_DUPLICATE_CODE = HTTPException(
    status_code=status.HTTP_409_CONFLICT,
    detail="A patient with that participant code already exists.",
)


@router.get("", response_model=list[PatientRead])
async def list_patients(
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> list[Patient]:
    result = await db.execute(select(Patient).order_by(Patient.created_at))
    return list(result.scalars().all())


@router.get("/{patient_id}", response_model=PatientRead)
async def get_patient(
    patient_id: uuid.UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Patient:
    patient = await db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found"
        )
    return patient


@router.post("", response_model=PatientRead, status_code=status.HTTP_201_CREATED)
async def create_patient(
    data: PatientCreate,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Patient:
    patient = Patient(**data.model_dump())
    db.add(patient)
    try:
        await db.flush()  # populate patient.id; raises on duplicate code
    except IntegrityError:
        await db.rollback()
        raise _DUPLICATE_CODE
    await log_action(
        db,
        user_id=current_user.id,
        action="create",
        entity_type="patient",
        entity_id=str(patient.id),
    )
    await db.commit()
    await db.refresh(patient)
    return patient


@router.patch("/{patient_id}", response_model=PatientRead)
async def update_patient(
    patient_id: uuid.UUID,
    data: PatientUpdate,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Patient:
    patient = await db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found"
        )
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(patient, field, value)
    await log_action(
        db,
        user_id=current_user.id,
        action="update",
        entity_type="patient",
        entity_id=str(patient.id),
    )
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise _DUPLICATE_CODE
    await db.refresh(patient)
    return patient


@router.delete("/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_patient(
    patient_id: uuid.UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> None:
    patient = await db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found"
        )
    patient_id_str = str(patient.id)
    await db.delete(patient)
    await log_action(
        db,
        user_id=current_user.id,
        action="delete",
        entity_type="patient",
        entity_id=patient_id_str,
    )
    await db.commit()
