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
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.audit import log_action
from app.auth.dependencies import CurrentUser
from app.celery_client import ANALYSIS_TASK, celery_client
from shared.config import settings
from shared.database import get_db
from shared.models import Analysis, Patient, Visit
from shared.schemas import AnalysisRead

router = APIRouter(
    prefix="/patients/{patient_id}/visits/{visit_id}/analyses",
    tags=["analyses"],
)

ALLOWED_ACTIONS = {"drink", "fugla", "shoulder_rom"}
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
) -> Analysis:
    await _get_visit_or_404(patient_id, visit_id, db)

    action = action.strip().lower()
    hand = hand.strip().lower()
    if action not in ALLOWED_ACTIONS:
        raise HTTPException(400, f"action must be one of {sorted(ALLOWED_ACTIONS)}")
    if hand not in ALLOWED_HANDS:
        raise HTTPException(400, f"hand must be one of {sorted(ALLOWED_HANDS)}")

    # One analysis per (visit, action, hand). Reject if one is in flight;
    # replace a finished one (delete it first so the unique constraint and
    # the new insert don't collide).
    existing = await db.execute(
        select(Analysis).where(
            Analysis.visit_id == visit_id,
            Analysis.action == action,
            Analysis.hand == hand,
        )
    )
    prior = existing.scalar_one_or_none()
    if prior is not None:
        if prior.status in ("queued", "processing"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"A {action}/{hand} analysis is already processing for "
                    "this visit. Wait for it to finish before re-uploading."
                ),
            )
        # Finished (complete/failed): remove it and its kept video, if any.
        old_video = Path(prior.video_path)
        await db.delete(prior)
        await db.commit()
        if old_video.is_file():
            old_video.unlink(missing_ok=True)

    # Save the video where the worker can read it. Name it by a fresh id.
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
        keep_video=keep_video,
        status="queued",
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

    # Enqueue the job (publishes to Redis; the worker picks it up).
    celery_client.send_task(
        ANALYSIS_TASK,
        kwargs={
            "analysis_id": str(analysis_id),
            "video_path": str(video_path),
            "action": action,
            "hand": hand,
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
    # Eager-load the result: async SQLAlchemy can't lazy-load on access.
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
