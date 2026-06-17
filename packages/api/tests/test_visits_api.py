import uuid

from httpx import AsyncClient

PATIENT_A = {
    "first_name": "Patient",
    "last_name": "A",
    "date_of_birth": "1990-01-01",
    "ward": "Ward A",
    "participant_code": "PA",
}
PATIENT_B = {
    "first_name": "Patient",
    "last_name": "B",
    "date_of_birth": "1985-02-02",
    "ward": "Ward B",
    "participant_code": "PB",
}
VISIT_PAYLOAD = {"date": "2026-06-08", "notes": "Initial assessment."}


async def _create_patient(client: AsyncClient, payload: dict) -> str:
    response = await client.post("/patients", json=payload)
    assert response.status_code == 201
    return response.json()["id"]


async def test_visits_require_auth(client: AsyncClient) -> None:
    response = await client.get(f"/patients/{uuid.uuid4()}/visits")
    assert response.status_code == 401


async def test_create_visit_sets_clinician_automatically(
    auth_client: AsyncClient, test_user
) -> None:
    patient_id = await _create_patient(auth_client, PATIENT_A)

    response = await auth_client.post(
        f"/patients/{patient_id}/visits", json=VISIT_PAYLOAD
    )
    assert response.status_code == 201
    visit = response.json()
    assert visit["notes"] == "Initial assessment."
    # clinician_id is set from the logged-in user, not the request body.
    assert visit["clinician_id"] == str(test_user.id)
    assert visit["patient_id"] == patient_id


async def test_list_visits_for_patient(auth_client: AsyncClient) -> None:
    patient_id = await _create_patient(auth_client, PATIENT_A)
    await auth_client.post(f"/patients/{patient_id}/visits", json=VISIT_PAYLOAD)

    response = await auth_client.get(f"/patients/{patient_id}/visits")
    assert response.status_code == 200
    assert len(response.json()) == 1


async def test_update_visit_note(auth_client: AsyncClient) -> None:
    patient_id = await _create_patient(auth_client, PATIENT_A)
    visit = (
        await auth_client.post(
            f"/patients/{patient_id}/visits", json=VISIT_PAYLOAD
        )
    ).json()

    response = await auth_client.patch(
        f"/patients/{patient_id}/visits/{visit['id']}",
        json={"notes": "Updated SOAP note."},
    )
    assert response.status_code == 200
    assert response.json()["notes"] == "Updated SOAP note."


async def test_delete_visit(auth_client: AsyncClient) -> None:
    patient_id = await _create_patient(auth_client, PATIENT_A)
    visit = (
        await auth_client.post(
            f"/patients/{patient_id}/visits", json=VISIT_PAYLOAD
        )
    ).json()

    delete = await auth_client.delete(
        f"/patients/{patient_id}/visits/{visit['id']}"
    )
    assert delete.status_code == 204

    get = await auth_client.get(
        f"/patients/{patient_id}/visits/{visit['id']}"
    )
    assert get.status_code == 404


async def test_visit_ownership_guard(auth_client: AsyncClient) -> None:
    """A visit belonging to patient A must not be reachable via patient B."""
    patient_a = await _create_patient(auth_client, PATIENT_A)
    patient_b = await _create_patient(auth_client, PATIENT_B)

    visit = (
        await auth_client.post(
            f"/patients/{patient_a}/visits", json=VISIT_PAYLOAD
        )
    ).json()

    # Correct patient: found.
    ok = await auth_client.get(f"/patients/{patient_a}/visits/{visit['id']}")
    assert ok.status_code == 200

    # Wrong patient: must 404, not leak patient A's visit.
    leaked = await auth_client.get(
        f"/patients/{patient_b}/visits/{visit['id']}"
    )
    assert leaked.status_code == 404
