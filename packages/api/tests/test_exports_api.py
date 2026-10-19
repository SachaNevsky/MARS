# packages/api/tests/test_exports_api.py

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from shared.models import Analysis, Result

PATIENT = {
    "first_name": "Ex",
    "last_name": "Port",
    "date_of_birth": "1970-01-01",
    "ward": "Ward A",
    "participant_code": "PEXPORT",
    "affected_side": "right",
    "dominant_hand": "right",
}
METRICS = [
    "shoulder flexion rom deg",
    "shoulder abduction rom deg",
    "elbow flexion rom deg",
    "wrist movement units",
    "trunk max angular displacement deg",
]
SUMMARY = {
    "shoulder flexion rom deg": 40.0,
    "shoulder abduction rom deg": 30.0,
    "elbow flexion rom deg": 80.0,
    "wrist movement units": 9.0,
    "trunk max angular displacement deg": 4.5,
    "shoulder flexion max deg": 120.0,
}


async def _patient(client: AsyncClient, **overrides: Any) -> str:
    response = await client.post("/patients", json={**PATIENT, **overrides})
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def _visit(client: AsyncClient, patient_id: str, day: str) -> str:
    response = await client.post(
        f"/patients/{patient_id}/visits", json={"date": day, "notes": ""}
    )
    return response.json()["id"]


async def _analysis(
    db: AsyncSession,
    visit_id: str,
    action: str,
    hand: str,
    scale: float,
    phase: str | None = None,
    minutes: int = 0,
) -> None:
    analysis_id = uuid.uuid4()
    created = datetime(2026, 10, 1, 10, tzinfo=timezone.utc) + timedelta(minutes=minutes)
    db.add(
        Analysis(
            id=analysis_id,
            visit_id=uuid.UUID(visit_id),
            video_path="/tmp/none.mp4",
            action=action,
            hand=hand,
            number=minutes + 1,
            status="complete",
            phase=phase,
            tags=[],
            notes="KTape applied" if phase == "post" else "",
            created_at=created,
            result=Result(
                analysis_id=analysis_id,
                kinematics_json=[],
                summary_json={k: v * scale for k, v in SUMMARY.items()},
            ),
        )
    )
    await db.flush()


async def _seeded(client: AsyncClient, db: AsyncSession) -> tuple[str, list[str]]:
    patient_id = await _patient(client)
    visits = [
        await _visit(client, patient_id, day)
        for day in ("2026-10-01", "2026-10-08", "2026-10-15")
    ]
    for index, visit_id in enumerate(visits):
        scale = 1 + index * 0.2
        await _analysis(db, visit_id, "drink_cup", "right", scale, "pre", 0)
        await _analysis(db, visit_id, "drink_cup", "left", 1.5, "pre", 1)
        await _analysis(db, visit_id, "drink_cup", "right", scale * 1.1, "post", 2)
        await _analysis(db, visit_id, "shoulder_flexion", "right", scale, None, 3)
    return patient_id, visits


def _session(visit_id: str, **overrides: Any) -> dict[str, Any]:
    return {
        "audience": "session",
        "scope": {"kind": "visit", "visit_id": visit_id},
        "actions": [
            {"action": "drink_cup", "metrics": METRICS},
            {"action": "shoulder_flexion"},
        ],
        "show_change": True,
        "include_percent_unaffected": True,
        "summary_text": "No pain reported.",
        "timezone": "Europe/London",
        **overrides,
    }


def _handover(**overrides: Any) -> dict[str, Any]:
    return {
        "audience": "handover",
        "scope": {"kind": "range", "date_from": "2026-10-01", "date_to": "2026-10-31"},
        "actions": [
            {"action": "drink_cup", "metrics": METRICS, "comment": "Better reach."},
            {"action": "shoulder_flexion", "comment": "Near the other side."},
        ],
        "show_post": True,
        "include_method": True,
        "include_best": True,
        "include_percent_unaffected": True,
        "summary_text": "Steady gains.",
        "timezone": "Europe/London",
        **overrides,
    }


def _url(patient_id: str) -> str:
    return f"/patients/{patient_id}/exports/pdf"


async def test_export_requires_auth(client: AsyncClient) -> None:
    response = await client.post(_url(str(uuid.uuid4())), json=_handover())
    assert response.status_code == 401


async def test_session_summary_pdf(auth_client: AsyncClient, db_session: AsyncSession) -> None:
    patient_id, visits = await _seeded(auth_client, db_session)
    response = await auth_client.post(_url(patient_id), json=_session(visits[-1]))
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert "MARS_PEXPORT_session_" in response.headers["content-disposition"]


async def test_handover_summary_pdf(auth_client: AsyncClient, db_session: AsyncSession) -> None:
    patient_id, _ = await _seeded(auth_client, db_session)
    response = await auth_client.post(_url(patient_id), json=_handover())
    assert response.status_code == 200, response.text
    assert response.content.startswith(b"%PDF")


async def test_progress_summary_with_recommendation(
    auth_client: AsyncClient, db_session: AsyncSession
) -> None:
    patient_id, _ = await _seeded(auth_client, db_session)
    body = _handover(audience="progress", recommendation="Continue rehab twice weekly.")
    response = await auth_client.post(_url(patient_id), json=body)
    assert response.status_code == 200, response.text
    assert response.content.startswith(b"%PDF")


async def test_progress_summary_for_one_visit(
    auth_client: AsyncClient, db_session: AsyncSession
) -> None:
    patient_id, visits = await _seeded(auth_client, db_session)
    body = _handover(audience="progress", scope={"kind": "visit", "visit_id": visits[0]})
    response = await auth_client.post(_url(patient_id), json=body)
    assert response.status_code == 200, response.text


async def test_session_needs_a_single_visit(
    auth_client: AsyncClient, db_session: AsyncSession
) -> None:
    patient_id, _ = await _seeded(auth_client, db_session)
    response = await auth_client.post(_url(patient_id), json=_handover(audience="session"))
    assert response.status_code == 400
    assert "one visit" in response.json()["detail"]


async def test_patient_audience_rejected(
    auth_client: AsyncClient, db_session: AsyncSession
) -> None:
    patient_id, _ = await _seeded(auth_client, db_session)
    response = await auth_client.post(_url(patient_id), json=_handover(audience="patient"))
    assert response.status_code == 400
    assert "not available" in response.json()["detail"]


async def test_functional_action_needs_a_metric(
    auth_client: AsyncClient, db_session: AsyncSession
) -> None:
    patient_id, _ = await _seeded(auth_client, db_session)
    body = _handover(actions=[{"action": "drink_cup", "metrics": []}])
    response = await auth_client.post(_url(patient_id), json=body)
    assert response.status_code == 400
    assert "Drinking from a cup" in response.json()["detail"]


async def test_percent_needs_unaffected_arm(
    auth_client: AsyncClient, db_session: AsyncSession
) -> None:
    patient_id, _ = await _seeded(auth_client, db_session)
    body = _handover(include_unaffected=False, include_percent_unaffected=True)
    response = await auth_client.post(_url(patient_id), json=body)
    assert response.status_code == 400


async def test_hidden_and_unknown_actions_rejected(
    auth_client: AsyncClient, db_session: AsyncSession
) -> None:
    patient_id, _ = await _seeded(auth_client, db_session)
    body = _handover(actions=[{"action": "elbow_extension"}])
    response = await auth_client.post(_url(patient_id), json=body)
    assert response.status_code == 400


async def test_affected_side_needed_when_not_recorded(
    auth_client: AsyncClient, db_session: AsyncSession
) -> None:
    patient_id = await _patient(auth_client, affected_side=None, participant_code="PNOSIDE")
    visit_id = await _visit(auth_client, patient_id, "2026-10-01")
    await _analysis(db_session, visit_id, "drink_cup", "right", 1.0)
    actions = [{"action": "drink_cup", "metrics": METRICS}]

    missing = await auth_client.post(
        _url(patient_id), json=_session(visit_id, actions=actions)
    )
    assert missing.status_code == 400
    assert "affected side" in missing.json()["detail"]

    given = await auth_client.post(
        _url(patient_id), json=_session(visit_id, actions=actions, affected_side="right")
    )
    assert given.status_code == 200, given.text


async def test_action_without_trials_rejected(
    auth_client: AsyncClient, db_session: AsyncSession
) -> None:
    patient_id, visits = await _seeded(auth_client, db_session)
    body = _session(visits[0], actions=[{"action": "comb_hair", "metrics": METRICS}])
    response = await auth_client.post(_url(patient_id), json=body)
    assert response.status_code == 400
    assert "Comb hair" in response.json()["detail"]


async def test_empty_date_range_rejected(
    auth_client: AsyncClient, db_session: AsyncSession
) -> None:
    patient_id, _ = await _seeded(auth_client, db_session)
    body = _handover(scope={"kind": "range", "date_from": "2025-01-01", "date_to": "2025-01-31"})
    response = await auth_client.post(_url(patient_id), json=body)
    assert response.status_code == 400


async def test_visit_of_another_patient_is_not_found(
    auth_client: AsyncClient, db_session: AsyncSession
) -> None:
    _, visits = await _seeded(auth_client, db_session)
    other = await _patient(auth_client, participant_code="POTHER")
    response = await auth_client.post(_url(other), json=_session(visits[0]))
    assert response.status_code == 404


async def test_patient_side_fields_round_trip(auth_client: AsyncClient) -> None:
    patient_id = await _patient(auth_client)
    body = (await auth_client.get(f"/patients/{patient_id}")).json()
    assert body["affected_side"] == "right"
    assert body["dominant_hand"] == "right"

    updated = await auth_client.patch(
        f"/patients/{patient_id}", json={"affected_side": "left", "dominant_hand": None}
    )
    assert updated.json()["affected_side"] == "left"
    assert updated.json()["dominant_hand"] is None

    invalid = await auth_client.patch(
        f"/patients/{patient_id}", json={"affected_side": "middle"}
    )
    assert invalid.status_code == 422


async def test_visits_include_clinician_name(auth_client: AsyncClient) -> None:
    patient_id = await _patient(auth_client)
    await _visit(auth_client, patient_id, "2026-10-01")
    visits = (await auth_client.get(f"/patients/{patient_id}/visits")).json()
    assert visits[0]["clinician_name"] == "Test Clinician"
