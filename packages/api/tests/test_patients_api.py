from httpx import AsyncClient
import pytest

PATIENT_PAYLOAD = {
    "first_name": "Jane",
    "last_name": "Doe",
    "date_of_birth": "1990-05-15",
    "ward": "Ward A",
    "participant_code": "P001",
}


async def test_list_patients_requires_auth(client: AsyncClient) -> None:
    response = await client.get("/patients")
    assert response.status_code == 401


async def test_create_and_list_patient(auth_client: AsyncClient) -> None:
    create = await auth_client.post("/patients", json=PATIENT_PAYLOAD)
    assert create.status_code == 201
    created = create.json()
    assert created["first_name"] == "Jane"
    assert created["participant_code"] == "P001"
    assert "id" in created

    listing = await auth_client.get("/patients")
    assert listing.status_code == 200
    patients = listing.json()
    assert len(patients) == 1
    assert patients[0]["id"] == created["id"]


async def test_get_single_patient(auth_client: AsyncClient) -> None:
    created = (
        await auth_client.post("/patients", json=PATIENT_PAYLOAD)
    ).json()

    response = await auth_client.get(f"/patients/{created['id']}")
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


async def test_get_missing_patient_404(auth_client: AsyncClient) -> None:
    import uuid

    response = await auth_client.get(f"/patients/{uuid.uuid4()}")
    assert response.status_code == 404


async def test_update_patient(auth_client: AsyncClient) -> None:
    created = (
        await auth_client.post("/patients", json=PATIENT_PAYLOAD)
    ).json()

    response = await auth_client.patch(
        f"/patients/{created['id']}",
        json={"last_name": "Smith"},
    )
    assert response.status_code == 200
    assert response.json()["last_name"] == "Smith"
    # Unchanged fields stay the same
    assert response.json()["participant_code"] == "P001"


async def test_delete_patient(auth_client: AsyncClient) -> None:
    created = (
        await auth_client.post("/patients", json=PATIENT_PAYLOAD)
    ).json()

    delete = await auth_client.delete(f"/patients/{created['id']}")
    assert delete.status_code == 204

    # Now gone
    get = await auth_client.get(f"/patients/{created['id']}")
    assert get.status_code == 404


@pytest.mark.filterwarnings(
    "ignore:transaction already deassociated:sqlalchemy.exc.SAWarning"
)
async def test_duplicate_participant_code_rejected(
    auth_client: AsyncClient,
) -> None:
    first = await auth_client.post("/patients", json=PATIENT_PAYLOAD)
    assert first.status_code == 201

    # Same participant_code again — DB unique constraint should reject it.
    second = await auth_client.post("/patients", json=PATIENT_PAYLOAD)
    assert second.status_code >= 400  # currently a 500 from the IntegrityError
