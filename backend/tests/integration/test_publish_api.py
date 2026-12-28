from datetime import date

from sqlalchemy import select

from app.models import (
    DraftAssignment,
    Employee,
    PublishedSnapshot,
    ScheduleWeek,
    ShiftTemplate,
)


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


def prepare_warning_week(client):
    shift = create_shift(client)
    employee = create_employee(client)
    week = create_week(client)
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
    warned = client.post(
        f"/api/v1/weeks/{week['id']}/assignments",
        json={
            "work_date": "2026-12-21",
            "shift_template_id": shift["id"],
            "employee_id": employee["id"],
        },
    )
    assert warned.status_code == 200
    assert "UNAVAILABLE_OR_UNSUBMITTED" in {
        item["code"] for item in warned.json()["validation"]["warnings"]
    }
    return week, shift, employee


def test_publish_requires_warning_ack_and_sets_version_and_token(owner_client):
    week, _, _ = prepare_warning_week(owner_client)

    rejected = owner_client.post(
        f"/api/v1/weeks/{week['id']}/publish",
        json={"acknowledge_warnings": False},
    )
    assert rejected.status_code == 409
    assert rejected.json()["code"] == "WARNINGS_NOT_ACKNOWLEDGED"

    published = owner_client.post(
        f"/api/v1/weeks/{week['id']}/publish",
        json={"acknowledge_warnings": True},
    )
    assert published.status_code == 200
    body = published.json()
    assert body["week"]["published_version"] == 1
    assert body["week"]["schedule_path"].startswith("/s/")
    assert body["week"]["is_dirty"] is False


def test_republish_keeps_old_snapshot_immutable_and_dirty_detection_works(
    owner_client, session_factory
):
    week, shift, employee = prepare_warning_week(owner_client)
    first = owner_client.post(
        f"/api/v1/weeks/{week['id']}/publish",
        json={"acknowledge_warnings": True},
    ).json()
    first_path = first["week"]["schedule_path"]

    rename = owner_client.patch(
        f"/api/v1/employees/{employee['id']}",
        json={"display_name": "小王 B"},
    )
    assert rename.status_code == 200
    shift_edit = owner_client.patch(
        f"/api/v1/shift-templates/{shift['id']}",
        json={"end_time": "17:00:00"},
    )
    assert shift_edit.status_code == 200

    dirty_workspace = owner_client.get(f"/api/v1/weeks/{week['id']}").json()
    assert dirty_workspace["week"]["is_dirty"] is True

    second = owner_client.post(
        f"/api/v1/weeks/{week['id']}/publish",
        json={"acknowledge_warnings": True},
    )
    assert second.status_code == 200
    second_body = second.json()
    assert second_body["week"]["published_version"] == 2
    assert second_body["week"]["schedule_path"] == first_path
    assert second_body["week"]["is_dirty"] is False

    with session_factory() as session:
        snapshots = list(
            session.scalars(
                select(PublishedSnapshot)
                .where(PublishedSnapshot.week_id == week["id"])
                .order_by(PublishedSnapshot.version)
            )
        )
        assert [item.version for item in snapshots] == [1, 2]
        v1 = snapshots[0].snapshot_json
        v2 = snapshots[1].snapshot_json
        assert v1["employees"][0]["display_name"] == "小王"
        assert v1["days"][0]["shifts"][0]["end_time"] == "16:00"
        assert v2["employees"][0]["display_name"] == "小王 B"
        assert v2["days"][0]["shifts"][0]["end_time"] == "17:00"


def test_publish_rejects_persisted_blocking_overlap(owner_client, session_factory):
    shift_a = create_shift(owner_client, "白班", "08:00:00", "16:00:00", 1)
    shift_b = create_shift(owner_client, "中班", "10:00:00", "18:00:00", 2)
    employee = create_employee(owner_client)
    week = create_week(owner_client)
    with session_factory() as session:
        session.add_all(
            [
                DraftAssignment(
                    week_id=week["id"],
                    work_date=date(2026, 12, 21),
                    shift_template_id=shift_a["id"],
                    employee_id=employee["id"],
                ),
                DraftAssignment(
                    week_id=week["id"],
                    work_date=date(2026, 12, 21),
                    shift_template_id=shift_b["id"],
                    employee_id=employee["id"],
                ),
            ]
        )
        session.commit()

    blocked = owner_client.post(
        f"/api/v1/weeks/{week['id']}/publish",
        json={"acknowledge_warnings": True},
    )
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "BLOCKING_ERRORS"


def test_reset_schedule_link_changes_only_that_week(owner_client):
    week_one, _, _ = prepare_warning_week(owner_client)
    first = owner_client.post(
        f"/api/v1/weeks/{week_one['id']}/publish",
        json={"acknowledge_warnings": True},
    ).json()
    week_two = create_week(owner_client, "2026-12-28")
    second = owner_client.post(
        f"/api/v1/weeks/{week_two['id']}/publish",
        json={"acknowledge_warnings": True},
    ).json()
    token_one = first["week"]["schedule_path"]
    token_two = second["week"]["schedule_path"]
    assert token_one != token_two

    reset = owner_client.post(
        f"/api/v1/weeks/{week_one['id']}/links/schedule/reset"
    )
    assert reset.status_code == 200
    assert reset.json()["week"]["schedule_path"] != token_one
    assert owner_client.get(
        f"/api/v1/weeks/{week_two['id']}"
    ).json()["week"]["schedule_path"] == token_two
