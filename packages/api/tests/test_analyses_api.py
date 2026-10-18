# packages/api/tests/test_analyses_api.py

import io
import uuid
from unittest.mock import patch

import pytest
from httpx import AsyncClient

PATIENT = {
    "first_name": "Ana",
    "last_name": "Lysis",
    "date_of_birth": "1990-01-01",
    "ward": "Ward A",
    "participant_code": "PANA",
}
VISIT = {"date": "2026-06-08", "notes": ""}


async def _patient_and_visit(client: AsyncClient) -> tuple[str, str]:
    patient_id = (await client.post("/patients", json=PATIENT)).json()["id"]
    visit_id = (
        await client.post(f"/patients/{patient_id}/visits", json=VISIT)
    ).json()["id"]
    return patient_id, visit_id


def _video() -> dict:
    return {"video": ("clip.mp4", io.BytesIO(b"fake video bytes"), "video/mp4")}


@pytest.fixture(autouse=True)
def _mock_enqueue(tmp_path):
    """Stop tests hitting Redis, and keep uploads out of the real dir."""
    with (
        patch("app.routers.analyses.celery_client.send_task") as send_task,
        patch("app.routers.analyses.settings.upload_dir", str(tmp_path)),
    ):
        yield send_task


async def test_analyses_require_auth(client: AsyncClient) -> None:
    r = await client.get(f"/patients/{uuid.uuid4()}/visits/{uuid.uuid4()}/analyses")
    assert r.status_code == 401


async def test_create_analysis(auth_client: AsyncClient, _mock_enqueue) -> None:
    patient_id, visit_id = await _patient_and_visit(auth_client)
    r = await auth_client.post(
        f"/patients/{patient_id}/visits/{visit_id}/analyses",
        files=_video(),
        data={"action": "drink_cup", "hand": "left"},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["action"] == "drink_cup"
    assert body["hand"] == "left"
    assert body["number"] == 1
    assert body["status"] == "queued"
    assert body["result"] is None
    _mock_enqueue.assert_called_once()


async def test_duplicate_action_hand_increments_number(
    auth_client: AsyncClient,
) -> None:
    patient_id, visit_id = await _patient_and_visit(auth_client)
    url = f"/patients/{patient_id}/visits/{visit_id}/analyses"

    first = await auth_client.post(
        url, files=_video(), data={"action": "drink_cup", "hand": "left"}
    )
    second = await auth_client.post(
        url, files=_video(), data={"action": "drink_cup", "hand": "left"}
    )
    assert first.json()["number"] == 1
    assert second.json()["number"] == 2


async def test_number_is_per_action_hand_group(auth_client: AsyncClient) -> None:
    patient_id, visit_id = await _patient_and_visit(auth_client)
    url = f"/patients/{patient_id}/visits/{visit_id}/analyses"

    drink_left = await auth_client.post(
        url, files=_video(), data={"action": "drink_cup", "hand": "left"}
    )
    drink_right = await auth_client.post(
        url, files=_video(), data={"action": "drink_cup", "hand": "right"}
    )
    # Different hand = its own group, starts at 1.
    assert drink_left.json()["number"] == 1
    assert drink_right.json()["number"] == 1


async def test_invalid_action_rejected(auth_client: AsyncClient) -> None:
    patient_id, visit_id = await _patient_and_visit(auth_client)
    r = await auth_client.post(
        f"/patients/{patient_id}/visits/{visit_id}/analyses",
        files=_video(),
        data={"action": "jumping", "hand": "left"},
    )
    assert r.status_code == 400


async def test_invalid_hand_rejected(auth_client: AsyncClient) -> None:
    patient_id, visit_id = await _patient_and_visit(auth_client)
    r = await auth_client.post(
        f"/patients/{patient_id}/visits/{visit_id}/analyses",
        files=_video(),
        data={"action": "drink_cup", "hand": "middle"},
    )
    assert r.status_code == 400


async def test_list_analyses(auth_client: AsyncClient) -> None:
    patient_id, visit_id = await _patient_and_visit(auth_client)
    url = f"/patients/{patient_id}/visits/{visit_id}/analyses"
    await auth_client.post(url, files=_video(), data={"action": "drink_cup", "hand": "left"})
    await auth_client.post(url, files=_video(), data={"action": "box_and_block", "hand": "right"})

    r = await auth_client.get(url)
    assert r.status_code == 200
    assert len(r.json()) == 2


async def test_get_single_analysis(auth_client: AsyncClient) -> None:
    patient_id, visit_id = await _patient_and_visit(auth_client)
    url = f"/patients/{patient_id}/visits/{visit_id}/analyses"
    created = (
        await auth_client.post(
            url, files=_video(), data={"action": "drink_cup", "hand": "left"}
        )
    ).json()

    r = await auth_client.get(f"{url}/{created['id']}")
    assert r.status_code == 200
    assert r.json()["id"] == created["id"]


async def test_analysis_ownership_guard(auth_client: AsyncClient) -> None:
    """A visit's analyses must not be reachable via the wrong patient."""
    patient_a, visit_a = await _patient_and_visit(auth_client)
    other = {**PATIENT, "participant_code": "POTHER", "last_name": "Other"}
    patient_b = (await auth_client.post("/patients", json=other)).json()["id"]

    leaked = await auth_client.get(
        f"/patients/{patient_b}/visits/{visit_a}/analyses"
    )
    assert leaked.status_code == 404

async def test_delete_analysis(auth_client: AsyncClient) -> None:
    patient_id, visit_id = await _patient_and_visit(auth_client)
    url = f"/patients/{patient_id}/visits/{visit_id}/analyses"
    created = (
        await auth_client.post(
            url, files=_video(), data={"action": "drink_cup", "hand": "left"}
        )
    ).json()

    deleted = await auth_client.delete(f"{url}/{created['id']}")
    assert deleted.status_code == 204

    assert (await auth_client.get(f"{url}/{created['id']}")).status_code == 404
    assert len((await auth_client.get(url)).json()) == 0


async def test_delete_analysis_keeps_numbering(auth_client: AsyncClient) -> None:
    """Numbers are stable: deleting #1 does not renumber #2."""
    patient_id, visit_id = await _patient_and_visit(auth_client)
    url = f"/patients/{patient_id}/visits/{visit_id}/analyses"
    first = (
        await auth_client.post(
            url, files=_video(), data={"action": "drink_cup", "hand": "left"}
        )
    ).json()
    await auth_client.post(
        url, files=_video(), data={"action": "drink_cup", "hand": "left"}
    )

    await auth_client.delete(f"{url}/{first['id']}")

    remaining = (await auth_client.get(url)).json()
    assert [a["number"] for a in remaining] == [2]