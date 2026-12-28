from io import BytesIO

from PIL import Image
from sqlalchemy import select

from app.models import Employee, ScheduleWeek, ShiftTemplate


def create_shift(client):
    response = client.post(
        "/api/v1/shift-templates",
        json={
            "name": "早班",
            "start_time": "08:00:00",
            "end_time": "16:00:00",
            "crosses_midnight": False,
            "sort_order": 1,
        },
    )
    assert response.status_code == 201
    return response.json()


def create_employee(client):
    response = client.post(
        "/api/v1/employees",
        json={"display_name": "小王", "personal_code": "1234"},
    )
    assert response.status_code == 201
    return response.json()


def prepare_published_week(client):
    shift = create_shift(client)
    employee = create_employee(client)
    week = client.post(
        "/api/v1/weeks", json={"week_start": "2026-12-21"}
    ).json()
    assert client.put(
        f"/api/v1/weeks/{week['id']}/requirements",
        json={
            "items": [
                {
                    "work_date": "2026-12-21",
                    "shift_template_id": shift["id"],
                    "required_count": 1,
                }
            ]
        },
    ).status_code == 200
    token = client.post(
        f"/api/v1/weeks/{week['id']}/collection/open"
    ).json()["week"]["availability_path"].split("/")[-1]
    assert client.put(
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
    ).status_code == 200
    assert client.post(
        f"/api/v1/weeks/{week['id']}/assignments",
        json={
            "work_date": "2026-12-21",
            "shift_template_id": shift["id"],
            "employee_id": employee["id"],
        },
    ).status_code == 200
    published = client.post(
        f"/api/v1/weeks/{week['id']}/publish",
        json={"acknowledge_warnings": True},
    )
    assert published.status_code == 200
    return published.json(), shift, employee


def test_public_schedule_dto_is_whitelist_and_reset_invalidates_old_token(
    owner_client,
):
    workspace, _, _ = prepare_published_week(owner_client)
    old_token = workspace["week"]["schedule_path"].split("/")[-1]

    response = owner_client.get(f"/api/public/schedules/{old_token}")
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "store_name",
        "week_start",
        "version",
        "published_at",
        "days",
        "employees",
    }
    assert set(body["days"][0]["shifts"][0]) == {
        "shift_template_id",
        "name",
        "start_time",
        "end_time",
        "crosses_midnight",
        "employees",
    }
    assert body["days"][0]["shifts"][0]["employees"] == [
        {"employee_id": body["employees"][0]["employee_id"], "display_name": "小王"}
    ]
    serialized = response.text
    for forbidden in [
        "required_count",
        "personal_code",
        "password",
        "session",
        "manager_id",
        "availability_token",
        "schedule_token",
    ]:
        assert forbidden not in serialized

    reset = owner_client.post(
        f"/api/v1/weeks/{workspace['week']['id']}/links/schedule/reset"
    )
    assert reset.status_code == 200
    new_token = reset.json()["week"]["schedule_path"].split("/")[-1]
    assert owner_client.get(f"/api/public/schedules/{old_token}").status_code == 404
    assert owner_client.get(f"/api/public/schedules/{new_token}").status_code == 200


def test_unknown_and_unpublished_tokens_return_404(owner_client):
    assert owner_client.get("/api/public/schedules/not-a-token").status_code == 404
    week = owner_client.post(
        "/api/v1/weeks", json={"week_start": "2026-12-21"}
    ).json()
    reset = owner_client.post(
        f"/api/v1/weeks/{week['id']}/links/schedule/reset"
    )
    token = reset.json()["week"]["schedule_path"].split("/")[-1]
    assert owner_client.get(f"/api/public/schedules/{token}").status_code == 404


def test_manager_and_public_image_endpoints(owner_client):
    week = owner_client.post(
        "/api/v1/weeks", json={"week_start": "2026-12-21"}
    ).json()
    assert owner_client.get(
        f"/api/v1/weeks/{week['id']}/image"
    ).status_code == 404

    workspace, _, _ = prepare_published_week(owner_client)
    public_token = workspace["week"]["schedule_path"].split("/")[-1]

    public_image = owner_client.get(
        f"/api/public/schedules/{public_token}/image"
    )
    manager_image = owner_client.get(
        f"/api/v1/weeks/{workspace['week']['id']}/image"
    )

    for response in [public_image, manager_image]:
        assert response.status_code == 200
        assert response.headers["content-type"] == "image/png"
        assert response.headers["cache-control"] == "no-store"
        assert response.content.startswith(b"\x89PNG")
        image = Image.open(BytesIO(response.content))
        assert image.width == 1080
