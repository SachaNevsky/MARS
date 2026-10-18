# packages/api/app/routers/analyses.py

import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.audit import log_action
from app.auth.dependencies import CurrentUser
from app.celery_client import ANALYSIS_TASK, celery_client
from shared.config import settings
from shared.database import get_db
from shared.models import Analysis, Patient, Visit
from shared.schemas import AnalysisAnnotations, AnalysisRead

router = APIRouter(
    prefix="/patients/{patient_id}/visits/{visit_id}/analyses",
    tags=["analyses"],
)

ALLOWED_ACTIONS = {
    "drink_cup",
    "reach_shelf",
    "pick_up_cup",
    "comb_hair",
    "button_shirt",
    "box_and_block",
    "shoulder_flexion",
    "shoulder_extension",
    "shoulder_abduction",
    "elbow_flexion",
    "elbow_extension",
}
ALLOWED_HANDS = {"left", "right"}


async def _get_visit_or_404(
    patient_id: uuid.UUID, visit_id: uuid.UUID, db: AsyncSession
) -> Visit:
    """Fetch a visit, enforcing it belongs to the patient in the URL."""
    visit = await db.get(Visit, visit_id)
    if visit is None or visit.patient_id != patient_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Visit not found"
        )
    return visit


@router.post(
    "", response_model=AnalysisRead, status_code=status.HTTP_201_CREATED
)
async def create_analysis(
    patient_id: uuid.UUID,
    visit_id: uuid.UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    video: UploadFile = File(...),
    action: str = Form(...),
    hand: str = Form(...),
    keep_video: bool = Form(False),
    duration_ms: float | None = Form(None),
    phase: str | None = Form(None),
    tags: list[str] = Form([]),
    notes: str = Form(""),
) -> Analysis:
    await _get_visit_or_404(patient_id, visit_id, db)

    action = action.strip().lower()
    hand = hand.strip().lower()
    if action not in ALLOWED_ACTIONS:
        raise HTTPException(400, f"action must be one of {sorted(ALLOWED_ACTIONS)}")
    if hand not in ALLOWED_HANDS:
        raise HTTPException(400, f"hand must be one of {sorted(ALLOWED_HANDS)}")
    try:
        annotations = AnalysisAnnotations.model_validate(
            {"phase": phase or None, "tags": tags, "notes": notes}
        )
    except ValidationError as exc:
        raise HTTPException(
            400, f"Invalid annotations: {exc.errors()[0]['msg']}"
        ) from exc

    max_number = await db.scalar(
        select(func.max(Analysis.number)).where(
            Analysis.visit_id == visit_id,
            Analysis.action == action,
            Analysis.hand == hand,
        )
    )
    next_number = (max_number or 0) + 1

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    analysis_id = uuid.uuid4()
    video_path = (upload_dir / f"{analysis_id}.mp4").resolve()
    with video_path.open("wb") as f:
        content = await video.read()
        f.write(content)

    analysis = Analysis(
        id=analysis_id,
        visit_id=visit_id,
        video_path=str(video_path),
        action=action,
        hand=hand,
        number=next_number,
        keep_video=keep_video,
        status="queued",
        phase=annotations.phase,
        tags=annotations.tags,
        notes=annotations.notes,
    )
    
    db.add(analysis)
    await log_action(
        db,
        user_id=current_user.id,
        action="create",
        entity_type="analysis",
        entity_id=str(analysis_id),
    )
    await db.commit()
    await db.refresh(analysis, attribute_names=["result"])

    celery_client.send_task(
        ANALYSIS_TASK,
        kwargs={
            "analysis_id": str(analysis_id),
            "video_path": str(video_path),
            "action": action,
            "hand": hand,
            "duration_ms": duration_ms,
        },
    )

    return analysis


@router.get("", response_model=list[AnalysisRead])
async def list_analyses(
    patient_id: uuid.UUID,
    visit_id: uuid.UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> list[Analysis]:
    await _get_visit_or_404(patient_id, visit_id, db)
    result = await db.execute(
        select(Analysis)
        .where(Analysis.visit_id == visit_id)
        .order_by(Analysis.created_at.desc())
        .options(selectinload(Analysis.result))
    )
    return list(result.scalars().all())


@router.get("/{analysis_id}", response_model=AnalysisRead)
async def get_analysis(
    patient_id: uuid.UUID,
    visit_id: uuid.UUID,
    analysis_id: uuid.UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Analysis:
    await _get_visit_or_404(patient_id, visit_id, db)
    result = await db.execute(
        select(Analysis)
        .where(Analysis.id == analysis_id, Analysis.visit_id == visit_id)
        .options(selectinload(Analysis.result))
    )
    analysis = result.scalar_one_or_none()
    if analysis is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found"
        )
    return analysis

@router.patch("/{analysis_id}", response_model=AnalysisRead)
async def update_analysis_annotations(
    patient_id: uuid.UUID,
    visit_id: uuid.UUID,
    analysis_id: uuid.UUID,
    data: AnalysisAnnotations,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Analysis:
    """Replace an analysis's intervention phase, tags and notes."""
    await _get_visit_or_404(patient_id, visit_id, db)
    result = await db.execute(
        select(Analysis)
        .where(Analysis.id == analysis_id, Analysis.visit_id == visit_id)
        .options(selectinload(Analysis.result))
    )
    analysis = result.scalar_one_or_none()
    if analysis is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found"
        )

    analysis.phase = data.phase
    analysis.tags = data.tags
    analysis.notes = data.notes
    await log_action(
        db,
        user_id=current_user.id,
        action="update",
        entity_type="analysis",
        entity_id=str(analysis.id),
    )
    await db.commit()
    return analysis


@router.get("/{analysis_id}/video")
async def get_analysis_video(
    patient_id: uuid.UUID,
    visit_id: uuid.UUID,
    analysis_id: uuid.UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    """Serve the stored video, when the clinician chose to keep it."""
    await _get_visit_or_404(patient_id, visit_id, db)

    analysis = await db.scalar(
        select(Analysis).where(
            Analysis.id == analysis_id,
            Analysis.visit_id == visit_id,
        )
    )
    if analysis is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found"
        )

    path = Path(analysis.video_path)
    if not analysis.keep_video or not path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No stored video for this analysis",
        )
    with path.open("rb") as f:
        header = f.read(12)
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        media_type = "video/webm"  # EBML magic
    elif header[4:8] == b"ftyp":
        media_type = "video/mp4"
    else:
        media_type = "application/octet-stream"

    return FileResponse(path, media_type=media_type)

@router.delete("/{analysis_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_analysis(
    patient_id: uuid.UUID,
    visit_id: uuid.UUID,
    analysis_id: uuid.UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete an analysis, its result (via cascade), and any stored video."""
    await _get_visit_or_404(patient_id, visit_id, db)

    analysis = await db.scalar(
        select(Analysis).where(
            Analysis.id == analysis_id,
            Analysis.visit_id == visit_id,
        )
    )
    if analysis is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found"
        )

    video = Path(analysis.video_path)
    await db.delete(analysis)
    await log_action(
        db,
        user_id=current_user.id,
        action="delete",
        entity_type="analysis",
        entity_id=str(analysis_id),
    )
    await db.commit()

    if video.is_file():
        video.unlink(missing_ok=True)

patient_analyses_router = APIRouter(
    prefix="/patients/{patient_id}/analyses",
    tags=["analyses"],
)


@patient_analyses_router.get("", response_model=list[AnalysisRead])
async def list_patient_analyses(
    patient_id: uuid.UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> list[Analysis]:
    """Every analysis for a patient, across all visits, for progress charts."""
    patient = await db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found"
        )

    result = await db.execute(
        select(Analysis)
        .join(Visit, Analysis.visit_id == Visit.id)
        .where(Visit.patient_id == patient_id)
        .order_by(Analysis.created_at)
        .options(selectinload(Analysis.result))
    )
    return list(result.scalars().all())