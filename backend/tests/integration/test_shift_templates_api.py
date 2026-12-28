from fastapi.testclient import TestClient

from app.core.security import hash_token
from app.main import app
from app.models import PilotInvite


def create_shift(client, name="早班", start="08:00:00", end="16:00:00", crosses=False, order=0):
    return client.post(
        "/api/v1/shift-templates",
        json={
            "name": name,
            "start_time": start,
            "end_time": end,
            "crosses_midnight": crosses,
            "sort_order": order,
        },
    )


def test_create_update_and_soft_deactivate_shift(owner_client):
    created = create_shift(owner_client, order=1)
    assert created.status_code == 201
    body = created.json()
    assert body["duration_minutes"] == 480
    assert body["is_active"] is True

    overnight = create_shift(
        owner_client,
        name="晚班",
        start="22:00:00",
        end="02:00:00",
        crosses=True,
        order=2,
    )
    assert overnight.status_code == 201
    assert overnight.json()["duration_minutes"] == 240

    invalid = create_shift(
        owner_client,
        name="错误班次",
        start="22:00:00",
        end="23:00:00",
        crosses=True,
        order=3,
    )
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "INVALID_SHIFT_TIME"

    shift_id = body["id"]
    updated = owner_client.patch(
        f"/api/v1/shift-templates/{shift_id}",
        json={"name": "早餐班", "end_time": "17:00:00"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "早餐班"
    assert updated.json()["duration_minutes"] == 540

    assert owner_client.post(
        f"/api/v1/shift-templates/{shift_id}/deactivate"
    ).status_code == 200
    assert owner_client.get("/api/v1/shift-templates").json() == [
        overnight.json()
    ]
    all_shifts = owner_client.get(
        "/api/v1/shift-templates?include_inactive=true"
    ).json()
    assert {item["id"] for item in all_shifts} == {shift_id, overnight.json()["id"]}


def test_active_shift_cap_allows_replacement_after_deactivation(owner_client):
    ids = []
    for index in range(10):
        response = create_shift(
            owner_client,
            name=f"班次{index + 1}",
            start=f"{index + 8:02d}:00:00",
            end=f"{index + 9:02d}:00:00",
            order=index,
        )
        assert response.status_code == 201
        ids.append(response.json()["id"])

    blocked = create_shift(owner_client, name="第 11 班", order=11)
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "SHIFT_LIMIT"

    assert owner_client.post(
        f"/api/v1/shift-templates/{ids[0]}/deactivate"
    ).status_code == 200
    assert create_shift(owner_client, name="替补班次", order=12).status_code == 201


def test_shift_template_cross_store_isolation(owner_client, session_factory):
    shift = create_shift(owner_client).json()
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
        assert other_owner.get("/api/v1/shift-templates").json() == []
        assert other_owner.patch(
            f"/api/v1/shift-templates/{shift['id']}",
            json={"name": "越权"},
        ).status_code == 404
        assert other_owner.post(
            f"/api/v1/shift-templates/{shift['id']}/deactivate"
        ).status_code == 404
