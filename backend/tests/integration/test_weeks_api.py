from fastapi.testclient import TestClient

from app.core.security import hash_token
from app.main import app
from app.models import PilotInvite


def create_shift(client, name, start, end, order=0, crosses=False):
    response = client.post(
        "/api/v1/shift-templates",
        json={
            "name": name,
            "start_time": start,
            "end_time": end,
            "crosses_midnight": crosses,
            "sort_order": order,
        },
    )
    assert response.status_code == 201
    return response.json()


def create_week(client, week_start):
    return client.post("/api/v1/weeks", json={"week_start": week_start})


def set_requirements(client, week_id, items):
    return client.put(f"/api/v1/weeks/{week_id}/requirements", json={"items": items})


def seed_previous_week(owner_client):
    early = create_shift(owner_client, "早班", "08:00:00", "16:00:00", 1)
    late = create_shift(owner_client, "晚班", "16:00:00", "22:00:00", 2)
    archived = create_shift(owner_client, "旧班", "22:00:00", "23:00:00", 3)

    week = create_week(owner_client, "2026-12-21").json()
    payload = [
        {"work_date": "2026-12-21", "shift_template_id": early["id"], "required_count": 3},
        {"work_date": "2026-12-22", "shift_template_id": late["id"], "required_count": 2},
        {"work_date": "2026-12-22", "shift_template_id": archived["id"], "required_count": 1},
    ]
    assert set_requirements(owner_client, week["id"], payload).status_code == 200
    assert owner_client.post(
        f"/api/v1/shift-templates/{archived['id']}/deactivate"
    ).status_code == 200
    return {"week": week, "early": early, "late": late, "archived": archived}


def test_create_week_requires_monday_copies_latest_active_requirements_and_is_idempotent(
    owner_client,
):
    seeded = seed_previous_week(owner_client)

    invalid = create_week(owner_client, "2026-12-16")
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "WEEK_START_NOT_MONDAY"

    created = create_week(owner_client, "2026-12-28")
    assert created.status_code == 201
    body = created.json()
    assert body["week_start"] == "2026-12-28"
    assert body["published_version"] == 0
    assert body["availability_path"] is None
    assert body["schedule_path"] is None

    workspace = owner_client.get(f"/api/v1/weeks/{body['id']}").json()
    assert workspace["week"]["week_start"] == "2026-12-28"
    assert workspace["requirements"] == [
        {
            "work_date": "2026-12-28",
            "shift_template_id": seeded["early"]["id"],
            "required_count": 3,
        },
        {
            "work_date": "2026-12-29",
            "shift_template_id": seeded["late"]["id"],
            "required_count": 2,
        },
    ]

    reopened = create_week(owner_client, "2026-12-28")
    assert reopened.status_code == 200
    assert reopened.json()["id"] == body["id"]

    summaries = owner_client.get("/api/v1/weeks").json()
    assert [item["week_start"] for item in summaries] == ["2026-12-28", "2026-12-21"]
    assert all(item["has_draft"] is False for item in summaries)


def test_requirement_validation_and_full_replacement(owner_client):
    week = create_week(owner_client, "2026-12-21").json()
    early = create_shift(owner_client, "早班", "08:00:00", "16:00:00", 1)

    too_many = set_requirements(
        owner_client,
        week["id"],
        [{"work_date": "2026-12-21", "shift_template_id": early["id"], "required_count": 26}],
    )
    assert too_many.status_code == 422

    outside = set_requirements(
        owner_client,
        week["id"],
        [{"work_date": "2026-12-28", "shift_template_id": early["id"], "required_count": 1}],
    )
    assert outside.status_code == 422
    assert outside.json()["code"] == "WORK_DATE_OUTSIDE_WEEK"

    valid = set_requirements(
        owner_client,
        week["id"],
        [
            {"work_date": "2026-12-21", "shift_template_id": early["id"], "required_count": 2},
            {"work_date": "2026-12-22", "shift_template_id": early["id"], "required_count": 0},
        ],
    )
    assert valid.status_code == 200
    assert valid.json()["requirements"] == [
        {"work_date": "2026-12-21", "shift_template_id": early["id"], "required_count": 2},
        {"work_date": "2026-12-22", "shift_template_id": early["id"], "required_count": 0},
    ]

    replacement = set_requirements(
        owner_client,
        week["id"],
        [{"work_date": "2026-12-23", "shift_template_id": early["id"], "required_count": 1}],
    )
    assert replacement.status_code == 200
    assert replacement.json()["requirements"] == [
        {"work_date": "2026-12-23", "shift_template_id": early["id"], "required_count": 1}
    ]


def test_workspace_contains_active_roster_and_no_private_fields(owner_client):
    week = create_week(owner_client, "2026-12-21").json()
    shift = create_shift(owner_client, "早班", "08:00:00", "16:00:00", 1)
    employee = owner_client.post(
        "/api/v1/employees",
        json={"display_name": "小王", "personal_code": "1234", "max_weekly_hours": 40},
    ).json()
    assert set_requirements(
        owner_client,
        week["id"],
        [{"work_date": "2026-12-21", "shift_template_id": shift["id"], "required_count": 1}],
    ).status_code == 200

    workspace = owner_client.get(f"/api/v1/weeks/{week['id']}").json()
    assert workspace["store"]["name"] == "测试门店"
    assert workspace["employees"] == [
        {
            "id": employee["id"],
            "display_name": "小王",
            "is_active": True,
            "max_weekly_hours": 40,
        }
    ]
    assert workspace["shift_templates"][0]["duration_minutes"] == 480
    assert workspace["availability"] == [
        {
            "employee_id": employee["id"],
            "display_name": "小王",
            "submitted": False,
            "submitted_at": None,
        }
    ]
    assert workspace["draft_assignments"] == []
    assert workspace["validation"]["blocking_errors"] == []
    assert workspace["validation"]["warnings"][0]["code"] == "UNDERSTAFFED"
    assert workspace["validation"]["employee_minutes"] == {
        str(employee["id"]): 0
    }
    serialized = owner_client.get(f"/api/v1/weeks/{week['id']}").text
    assert "personal_code" not in serialized


def test_week_endpoints_are_store_scoped(owner_client, session_factory):
    week = create_week(owner_client, "2026-12-21").json()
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
        assert other_owner.get("/api/v1/weeks").json() == []
        assert other_owner.get(f"/api/v1/weeks/{week['id']}").status_code == 404
        assert other_owner.put(
            f"/api/v1/weeks/{week['id']}/requirements", json={"items": []}
        ).status_code == 404
