# packages/api/app/routers/exports.py

import math
import re
import uuid
from collections.abc import Sequence
from datetime import datetime, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.audit import log_action
from app.auth.dependencies import CurrentUser
from app.reports.catalogue import ACTIONS_BY_VALUE, action_order, metrics_for
from app.reports.compute import (
    Phase,
    Selection,
    Side,
    Trial,
    VisitInfo,
    build_patient_summary,
    build_session_tables,
)
from app.reports.patient_report import (
    ReportContext,
    SummaryOptions,
    build_patient_summary as render_patient_summary,
    build_session_summary as render_session_summary,
    format_short_date,
)
from app.reports.rules import export_problems
from shared.database import get_db
from shared.models import Analysis, Patient, Result, Visit
from shared.schemas import ExportRequest

router = APIRouter(prefix="/patients/{patient_id}/exports", tags=["exports"])

def _resolve_timezone(name: str) -> tzinfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return timezone.utc


def _pdf_filename(participant_code: str, audience: str, generated_at: datetime) -> str:
    safe_code = re.sub(r"[^A-Za-z0-9_-]+", "-", participant_code).strip("-")
    return f"MARS_{safe_code or 'patient'}_{audience}_{generated_at:%Y-%m-%d}.pdf"


def _bad_request(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


def _summary_values(summary: object) -> dict[str, float]:
    if not isinstance(summary, dict):
        return {}
    return {
        key: float(value)
        for key, value in summary.items()
        if isinstance(key, str)
        and isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    }


def _side(value: str) -> Side | None:
    if value == "left":
        return "left"
    if value == "right":
        return "right"
    return None


def _phase(value: str | None) -> Phase | None:
    if value == "pre":
        return "pre"
    if value == "post":
        return "post"
    return None


def _trial(analysis: Analysis, tz: tzinfo) -> Trial | None:
    hand = _side(analysis.hand)
    if hand is None or analysis.result is None:
        return None
    return Trial(
        id=str(analysis.id),
        visit_id=str(analysis.visit_id),
        action=analysis.action,
        hand=hand,
        phase=_phase(analysis.phase),
        recorded_at=analysis.created_at.astimezone(tz),
        notes=analysis.notes,
        tags=tuple(analysis.tags),
        values=_summary_values(analysis.result.summary_json),
    )


def _visit_info(visit: Visit, analyses: Sequence[Analysis], tz: tzinfo) -> VisitInfo:
    times = [a.created_at for a in analyses if a.visit_id == visit.id]
    started = min(times) if times else visit.created_at
    return VisitInfo(
        id=str(visit.id),
        date=visit.date,
        started_at=started.astimezone(tz),
        clinician=visit.clinician_name,
    )


async def _visits_in_scope(
    db: AsyncSession, patient_id: uuid.UUID, data: ExportRequest
) -> list[Visit]:
    scope = data.scope
    if scope.kind == "visit":
        visit = await db.get(Visit, scope.visit_id)
        if visit is None or visit.patient_id != patient_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Visit not found"
            )
        return [visit]
    result = await db.execute(
        select(Visit)
        .where(
            Visit.patient_id == patient_id,
            Visit.date >= scope.date_from,
            Visit.date <= scope.date_to,
        )
        .order_by(Visit.date, Visit.created_at)
    )
    visits = list(result.scalars().all())
    if not visits:
        raise _bad_request("There are no visits in the selected date range.")
    return visits


def _selections(data: ExportRequest) -> list[Selection]:
    selections = [
        Selection(
            action=ACTIONS_BY_VALUE[item.action],
            metrics=metrics_for(ACTIONS_BY_VALUE[item.action], item.metrics),
            comment=item.comment if data.audience != "session" else "",
        )
        for item in data.actions
    ]
    return sorted(selections, key=lambda s: action_order(s.action.value))


@router.post("/pdf")
async def export_pdf(
    patient_id: uuid.UUID,
    data: ExportRequest,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Generate a session or patient summary PDF from the export options."""
    patient = await db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found"
        )

    problems = export_problems(data, _side(patient.affected_side or ""))
    if problems:
        raise _bad_request(" ".join(problems))
    affected_side = data.affected_side or _side(patient.affected_side or "")
    if affected_side is None:
        raise _bad_request("The patient's affected side is not recorded.")

    visits = await _visits_in_scope(db, patient_id, data)
    tz = _resolve_timezone(data.timezone)
    result = await db.execute(
        select(Analysis)
        .where(
            Analysis.visit_id.in_([v.id for v in visits]),
            Analysis.status == "complete",
        )
        .order_by(Analysis.created_at)
        .options(selectinload(Analysis.result).load_only(Result.summary_json))
    )
    analyses = list(result.scalars().all())
    trials = [t for t in (_trial(a, tz) for a in analyses) if t is not None]
    visit_infos = sorted(
        (_visit_info(v, analyses, tz) for v in visits),
        key=lambda v: (v.date, v.started_at),
    )

    selections = _selections(data)
    arms: set[str] = {"left", "right"} if data.include_unaffected else {affected_side}
    missing = [
        s.action.name
        for s in selections
        if not any(t.action == s.action.value and t.hand in arms for t in trials)
    ]
    if missing:
        raise _bad_request(
            f"No completed trials in the selected visits for: {', '.join(missing)}."
        )

    generated_at = datetime.now(tz)
    clinicians = list(dict.fromkeys(v.clinician for v in visit_infos))
    dominant_hand = _side(patient.dominant_hand or "")

    def context_for(scope_label: str, scope_value: str) -> ReportContext:
        return ReportContext(
            patient_name=f"{patient.first_name} {patient.last_name}",
            participant_code=patient.participant_code,
            date_of_birth=patient.date_of_birth,
            affected_side=affected_side,
            dominant_hand=dominant_hand,
            scope_label=scope_label,
            scope_value=scope_value,
            clinicians=clinicians,
            generated_by=current_user.name,
            generated_at=generated_at,
        )

    if data.audience == "session":
        visit = visit_infos[0]
        context = context_for(
            "Visit", f"{format_short_date(visit.date)}, {visit.started_at:%H:%M}"
        )
        tables = build_session_tables(
            visit,
            trials,
            selections,
            affected_side,
            data.include_unaffected,
            data.show_change,
            data.include_percent_unaffected,
            data.include_trial_notes,
        )
        pdf = await run_in_threadpool(
            render_session_summary,
            context,
            tables,
            observations=data.summary_text,
            include_percent=data.include_percent_unaffected,
        )
    else:
        first, last = visit_infos[0].date, visit_infos[-1].date
        scope = data.scope
        range_from = scope.date_from if scope.kind == "range" else first
        range_to = scope.date_to if scope.kind == "range" else last
        count = len(visit_infos)
        if scope.kind == "visit":
            context = context_for(
                "Visit", f"{format_short_date(first)}, {visit_infos[0].started_at:%H:%M}"
            )
        else:
            context = context_for(
                "Date range",
                f"{format_short_date(range_from)} - {format_short_date(range_to)} "
                f"({count} visit{'' if count == 1 else 's'})",
            )
        summary = build_patient_summary(
            visit_infos,
            trials,
            selections,
            affected_side,
            data.trend_value,
            data.include_unaffected,
            data.show_post,
            data.include_trial_notes,
        )
        options = SummaryOptions(
            audience="Handover" if data.audience == "handover" else "Progress",
            trend_value=data.trend_value,
            start=first,
            end=last,
            include_overview=data.include_overview,
            include_charts=data.include_charts,
            include_method=data.include_method,
            include_best=data.include_best,
            include_percent=data.include_percent_unaffected,
            include_unaffected=data.include_unaffected,
            show_post=data.show_post,
            include_notes=data.include_trial_notes,
            summary_text=data.summary_text,
        )
        pdf = await run_in_threadpool(render_patient_summary, context, summary, options)

    await log_action(
        db,
        user_id=current_user.id,
        action="export",
        entity_type="visit" if data.scope.kind == "visit" else "patient",
        entity_id=str(data.scope.visit_id if data.scope.kind == "visit" else patient.id),
    )
    await db.commit()

    filename = _pdf_filename(patient.participant_code, data.audience, generated_at)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )
