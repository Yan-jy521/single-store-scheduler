from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.security import hash_token
from app.main import app
from app.models import PilotInvite, PublishedSnapshot


def create_shift(client, name, start, end, order):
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


def create_employee(client, name, code):
    response = client.post(
        "/api/v1/employees",
        json={"display_name": name, "personal_code": code},
    )
    assert response.status_code == 201
    return response.json()


def create_week(client, week_start):
    response = client.post("/api/v1/weeks", json={"week_start": week_start})
    assert response.status_code == 201
    return response.json()


def set_requirements(client, week_id, items):
    response = client.put(
        f"/api/v1/weeks/{week_id}/requirements", json={"items": items}
    )
    assert response.status_code == 200
    return response.json()


def add_assignment(client, week_id, work_date, shift_id, employee_id):
    response = client.post(
        f"/api/v1/weeks/{week_id}/assignments",
        json={
            "work_date": work_date,
            "shift_template_id": shift_id,
            "employee_id": employee_id,
        },
    )
    assert response.status_code == 200
    return response.json()


def publish(client, week_id):
    response = client.post(
        f"/api/v1/weeks/{week_id}/publish",
        json={"acknowledge_warnings": True},
    )
    assert response.status_code == 200
    return response.json()


def open_token(client, week_id):
    response = client.post(f"/api/v1/weeks/{week_id}/collection/open")
    assert response.status_code == 200
    return response.json()["week"]["availability_path"].split("/")[-1]


def test_copy_uses_most_recent_earlier_published_week_and_skips_inactive(
    owner_client, session_factory
):
    day = create_shift(owner_client, "白班", "08:00:00", "16:00:00", 1)
    evening = create_shift(owner_client, "晚班", "16:00:00", "22:00:00", 2)
    archived = create_shift(owner_client, "旧班", "22:00:00", "23:00:00", 3)
    active_employee = create_employee(owner_client, "甲", "1111")
    leaving_employee = create_employee(owner_client, "乙", "2222")

    old_week = create_week(owner_client, "2026-12-07")
    set_requirements(
        owner_client,
        old_week["id"],
        [
            {
                "work_date": "2026-12-07",
                "shift_template_id": evening["id"],
                "required_count": 1,
            }
        ],
    )
    publish(owner_client, old_week["id"])

    recent_week = create_week(owner_client, "2026-12-14")
    set_requirements(
        owner_client,
        recent_week["id"],
        [
            {
                "work_date": "2026-12-14",
                "shift_template_id": day["id"],
                "required_count": 1,
            },
            {
                "work_date": "2026-12-14",
                "shift_template_id": archived["id"],
                "required_count": 1,
            },
        ],
    )
    add_assignment(
        owner_client,
        recent_week["id"],
        "2026-12-14",
        day["id"],
        active_employee["id"],
    )
    add_assignment(
        owner_client,
        recent_week["id"],
        "2026-12-14",
        archived["id"],
        leaving_employee["id"],
    )
    publish(owner_client, recent_week["id"])

    assert owner_client.post(
        f"/api/v1/employees/{leaving_employee['id']}/deactivate"
    ).status_code == 200
    assert owner_client.post(
        f"/api/v1/shift-templates/{archived['id']}/deactivate"
    ).status_code == 200

    target_week = create_week(owner_client, "2026-12-28")
    token = open_token(owner_client, target_week["id"])
    saved = owner_client.put(
        f"/api/public/availability/{token}/responses",
        json={
            "employee_id": active_employee["id"],
            "personal_code": "1111",
            "slots": [
                {
                    "date": "2026-12-28",
                    "shift_template_id": day["id"],
                    "available": True,
                }
            ],
        },
    )
    assert saved.status_code == 200
    target_workspace = add_assignment(
        owner_client,
        target_week["id"],
        "2026-12-28",
        day["id"],
        active_employee["id"],
    )
    old_target_assignment_id = target_workspace["draft_assignments"][0]["id"]
    published_target = publish(owner_client, target_week["id"])
    before_submitted_count = sum(
        1 for item in published_target["availability"] if item["submitted"]
    )

    response = owner_client.post(
        f"/api/v1/weeks/{target_week['id']}/copy-previous"
    )
    assert response.status_code == 200
    body = response.json()
    assert {item["employee_id"] for item in body["draft_assignments"]} == {
        active_employee["id"]
    }
    assert {item["shift_template_id"] for item in body["requirements"]} == {
        day["id"]
    }
    assert all(
        item["work_date"] in {
            "2026-12-28",
            "2026-12-29",
            "2026-12-30",
            "2026-12-31",
            "2027-01-01",
            "2027-01-02",
            "2027-01-03",
        }
        for item in body["requirements"]
    )
    assert body["draft_assignments"][0]["id"] != old_target_assignment_id
    assert sum(1 for item in body["availability"] if item["submitted"]) == (
        before_submitted_count
    )
    assert body["week"]["published_version"] == 1
    assert body["week"]["published_at"] == published_target["week"]["published_at"]
    with session_factory() as session:
        snapshot_count = session.scalar(
            select(func.count(PublishedSnapshot.id)).where(
                PublishedSnapshot.week_id == target_week["id"]
            )
        )
        assert snapshot_count == 1


def test_copy_without_earlier_published_week_returns_409(owner_client):
    week = create_week(owner_client, "2026-12-21")
    response = owner_client.post(
        f"/api/v1/weeks/{week['id']}/copy-previous"
    )
    assert response.status_code == 409
    assert response.json()["code"] == "NO_PREVIOUS_PUBLISHED_WEEK"


def test_copy_previous_is_store_scoped(owner_client, session_factory):
    week = create_week(owner_client, "2026-12-21")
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
        response = other_owner.post(
            f"/api/v1/weeks/{week['id']}/copy-previous"
        )
        assert response.status_code == 404
