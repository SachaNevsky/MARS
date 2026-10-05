# packages/api/app/routers/exports.py

import re
import uuid
from datetime import datetime, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import log_action
from app.auth.dependencies import CurrentUser
from app.reports.patient_report import build_patient_report
from shared.database import get_db
from shared.models import Patient, Visit
from shared.schemas import ExportRequest

router = APIRouter(prefix="/patients/{patient_id}/exports", tags=["exports"])


def _resolve_timezone(name: str) -> tzinfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return timezone.utc


def _pdf_filename(participant_code: str, generated_at: datetime) -> str:
    safe_code = re.sub(r"[^A-Za-z0-9_-]+", "-", participant_code).strip("-")
    return f"MARS_{safe_code or 'patient'}_{generated_at:%Y-%m-%d}.pdf"


@router.post("/pdf")
async def export_pdf(
    patient_id: uuid.UUID,
    data: ExportRequest,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Generate a PDF report for a patient, optionally limited to one visit."""
    patient = await db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found"
        )

    visit: Visit | None = None
    if data.visit_id is not None:
        visit = await db.get(Visit, data.visit_id)
        if visit is None or visit.patient_id != patient_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Visit not found"
            )

    generated_at = datetime.now(_resolve_timezone(data.timezone))
    pdf = await run_in_threadpool(
        build_patient_report,
        patient_name=f"{patient.first_name} {patient.last_name}",
        participant_code=patient.participant_code,
        visit_date=visit.date if visit is not None else None,
        generated_at=generated_at,
    )

    await log_action(
        db,
        user_id=current_user.id,
        action="export",
        entity_type="visit" if visit is not None else "patient",
        entity_id=str(visit.id if visit is not None else patient.id),
    )
    await db.commit()

    filename = _pdf_filename(patient.participant_code, generated_at)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )