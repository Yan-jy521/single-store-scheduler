import pytest
from fastapi.testclient import TestClient

from app.core.rate_limit import get_attempt_limiter
from app.core.security import hash_token
from app.main import app
from app.models import PilotInvite


@pytest.fixture(autouse=True)
def clear_limiter():
    limiter = get_attempt_limiter()
    limiter.reset()
    yield
    limiter.reset()


def create_shift(client, name="早班", start="08:00:00", end="16:00:00", order=1):
    response = client.post(
        "/api/v1/shift-templates",
        json={
            "name": name,
            "start_time": start,
            "end_time": end,
            "crosses_midnight": False,
            "sort_order": order,
        },
    )
    assert response.status_code == 201
    return response.json()


def create_employee(client, name="小王", code="1234"):
    response = client.post(
        "/api/v1/employees",
        json={"display_name": name, "personal_code": code},
    )
    assert response.status_code == 201
    return response.json()


def create_week(client, week_start="2026-12-21"):
    response = client.post("/api/v1/weeks", json={"week_start": week_start})
    assert response.status_code == 201
    return response.json()


def open_collection(client, week_id):
    response = client.post(f"/api/v1/weeks/{week_id}/collection/open")
    assert response.status_code == 200
    token = response.json()["week"]["availability_path"].split("/")[-1]
    return token, response.json()


def test_public_availability_round_trip_overwrite_lock_reopen_and_reset(owner_client):
    shift = create_shift(owner_client)
    employee = create_employee(owner_client)
    week = create_week(owner_client)
    token, workspace = open_collection(owner_client, week["id"])
    assert workspace["week"]["availability_path"] == f"/availability/{token}"

    metadata = owner_client.get(f"/api/public/availability/{token}").json()
    assert metadata["store_name"] == "测试门店"
    assert metadata["locked"] is False
    assert metadata["shifts"][0]["id"] == shift["id"]
    assert metadata["employees"] == [
        {"id": employee["id"], "display_name": "小王"}
    ]

    loaded = owner_client.post(
        f"/api/public/availability/{token}/load",
        json={"employee_id": employee["id"], "personal_code": "1234"},
    )
    assert loaded.status_code == 200
    assert len(loaded.json()["slots"]) == 7
    assert all(slot["available"] is False for slot in loaded.json()["slots"])
    assert loaded.json()["submitted"] is False

    saved = owner_client.put(
        f"/api/public/availability/{token}/responses",
        json={
            "employee_id": employee["id"],
            "personal_code": "1234",
            "slots": [
                {
                    "date": "2026-12-21",
                    "shift_template_id": shift["id"],
                    "available": True,
                }
            ],
        },
    )
    assert saved.status_code == 200
    saved_slots = saved.json()["slots"]
    assert len(saved_slots) == 7
    assert saved_slots[0]["date"] == "2026-12-21"
    assert saved_slots[0]["available"] is True
    assert all(slot["available"] is False for slot in saved_slots[1:])
    assert saved.json()["submitted_at"] is not None

    second_save = owner_client.put(
        f"/api/public/availability/{token}/responses",
        json={
            "employee_id": employee["id"],
            "personal_code": "1234",
            "slots": [
                {
                    "date": "2026-12-22",
                    "shift_template_id": shift["id"],
                    "available": True,
                }
            ],
        },
    )
    assert second_save.status_code == 200
    reloaded = owner_client.post(
        f"/api/public/availability/{token}/load",
        json={"employee_id": employee["id"], "personal_code": "1234"},
    ).json()
    assert reloaded["submitted"] is True
    assert [slot["available"] for slot in reloaded["slots"]] == [
        False,
        True,
        False,
        False,
        False,
        False,
        False,
    ]

    manager_workspace = owner_client.get(f"/api/v1/weeks/{week['id']}").json()
    assert manager_workspace["availability"][0]["submitted"] is True

    locked = owner_client.post(f"/api/v1/weeks/{week['id']}/collection/lock")
    assert locked.status_code == 200
    assert locked.json()["week"]["collection_status"] == "locked"
    blocked = owner_client.put(
        f"/api/public/availability/{token}/responses",
        json={
            "employee_id": employee["id"],
            "personal_code": "1234",
            "slots": [],
        },
    )
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "COLLECTION_LOCKED"
    assert owner_client.post(
        f"/api/public/availability/{token}/load",
        json={"employee_id": employee["id"], "personal_code": "1234"},
    ).status_code == 200

    reopened = open_collection(owner_client, week["id"])
    assert reopened[0] == token

    reset = owner_client.post(
        f"/api/v1/weeks/{week['id']}/links/availability/reset"
    )
    assert reset.status_code == 200
    new_token = reset.json()["week"]["availability_path"].split("/")[-1]
    assert new_token != token
    assert owner_client.get(f"/api/public/availability/{token}").status_code == 404
    assert owner_client.get(f"/api/public/availability/{new_token}").status_code == 200
    assert owner_client.post(
        f"/api/public/availability/{new_token}/load",
        json={"employee_id": employee["id"], "personal_code": "1234"},
    ).json()["submitted"] is True


def test_wrong_code_is_rate_limited_after_five_failures(owner_client):
    create_shift(owner_client)
    employee = create_employee(owner_client)
    week = create_week(owner_client)
    token, _ = open_collection(owner_client, week["id"])

    for _ in range(5):
        response = owner_client.post(
            f"/api/public/availability/{token}/load",
            json={"employee_id": employee["id"], "personal_code": "0000"},
        )
        assert response.status_code == 401
        assert response.json()["code"] == "INVALID_EMPLOYEE_CODE"

    blocked = owner_client.post(
        f"/api/public/availability/{token}/load",
        json={"employee_id": employee["id"], "personal_code": "1234"},
    )
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "RATE_LIMITED"


def test_wrong_store_employee_unknown_token_and_invalid_slots(
    owner_client, session_factory
):
    shift = create_shift(owner_client)
    employee = create_employee(owner_client)
    week = create_week(owner_client)
    token, _ = open_collection(owner_client, week["id"])

    assert owner_client.get("/api/public/availability/not-a-token").status_code == 404

    with session_factory() as session:
        session.add(PilotInvite(code_hash=hash_token("OTHER-INVITE"), note="other"))
        session.commit()
    with TestClient(app) as other_owner:
        assert other_owner.post(
            "/api/v1/auth/register",
            json={
                "invite_code": "OTHER-INVITE",
                "username": "other",
                "password": "StrongPass123!",
                "store_name": "另一家店",
            },
        ).status_code == 201
        other_employee = create_employee(other_owner, "别人", "9999")

    wrong_store = owner_client.post(
        f"/api/public/availability/{token}/load",
        json={"employee_id": other_employee["id"], "personal_code": "9999"},
    )
    assert wrong_store.status_code == 401
    assert wrong_store.json()["code"] == "INVALID_EMPLOYEE_CODE"

    inactive = create_shift(
        owner_client,
        name="旧班",
        start="16:00:00",
        end="17:00:00",
        order=2,
    )
    assert owner_client.post(
        f"/api/v1/shift-templates/{inactive['id']}/deactivate"
    ).status_code == 200
    bad_slot = owner_client.put(
        f"/api/public/availability/{token}/responses",
        json={
            "employee_id": employee["id"],
            "personal_code": "1234",
            "slots": [
                {
                    "date": "2026-12-21",
                    "shift_template_id": inactive["id"],
                    "available": True,
                }
            ],
        },
    )
    assert bad_slot.status_code == 422
    assert bad_slot.json()["code"] == "INVALID_AVAILABILITY_SLOT"

    duplicate = owner_client.put(
        f"/api/public/availability/{token}/responses",
        json={
            "employee_id": employee["id"],
            "personal_code": "1234",
            "slots": [
                {
                    "date": "2026-12-21",
                    "shift_template_id": shift["id"],
                    "available": True,
                },
                {
                    "date": "2026-12-21",
                    "shift_template_id": shift["id"],
                    "available": False,
                },
            ],
        },
    )
    assert duplicate.status_code == 422
    assert duplicate.json()["code"] == "DUPLICATE_AVAILABILITY_SLOT"
