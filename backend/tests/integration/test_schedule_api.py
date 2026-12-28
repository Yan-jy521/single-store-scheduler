from fastapi.testclient import TestClient

from app.core.security import hash_token
from app.main import app
from app.models import PilotInvite


def create_shift(
    client,
    name="班次",
    start="08:00:00",
    end="16:00:00",
    order=1,
    crosses=False,
):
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


def create_employee(client, name, code, max_weekly_hours=None):
    payload = {"display_name": name, "personal_code": code}
    if max_weekly_hours is not None:
        payload["max_weekly_hours"] = max_weekly_hours
    response = client.post("/api/v1/employees", json=payload)
    assert response.status_code == 201
    return response.json()


def create_week(client, week_start="2026-12-21"):
    response = client.post("/api/v1/weeks", json={"week_start": week_start})
    assert response.status_code == 201
    return response.json()


def set_requirements(client, week_id, items):
    response = client.put(
        f"/api/v1/weeks/{week_id}/requirements", json={"items": items}
    )
    assert response.status_code == 200


def open_token(client, week_id):
    response = client.post(f"/api/v1/weeks/{week_id}/collection/open")
    assert response.status_code == 200
    return response.json()["week"]["availability_path"].split("/")[-1]


def save_availability(client, token, employee, code, keys):
    response = client.put(
        f"/api/public/availability/{token}/responses",
        json={
            "employee_id": employee["id"],
            "personal_code": code,
            "slots": [
                {
                    "date": work_date,
                    "shift_template_id": shift_id,
                    "available": True,
                }
                for work_date, shift_id in keys
            ],
        },
    )
    assert response.status_code == 200


def add_assignment(client, week_id, work_date, shift_id, employee_id):
    return client.post(
        f"/api/v1/weeks/{week_id}/assignments",
        json={
            "work_date": work_date,
            "shift_template_id": shift_id,
            "employee_id": employee_id,
        },
    )


def warning_codes(workspace):
    return {item["code"] for item in workspace["validation"]["warnings"]}


def test_generate_fill_gaps_preserves_existing_and_returns_validation(owner_client):
    day = create_shift(owner_client, "白班", "08:00:00", "16:00:00", 1)
    evening = create_shift(owner_client, "晚班", "16:00:00", "22:00:00", 2)
    first = create_employee(owner_client, "甲", "1111")
    second = create_employee(owner_client, "乙", "2222")
    week = create_week(owner_client)
    set_requirements(
        owner_client,
        week["id"],
        [
            {"work_date": "2026-12-21", "shift_template_id": day["id"], "required_count": 2},
            {"work_date": "2026-12-22", "shift_template_id": evening["id"], "required_count": 1},
        ],
    )
    token = open_token(owner_client, week["id"])
    all_keys = [
        (work_date, shift_id)
        for work_date in [
            "2026-12-21",
            "2026-12-22",
            "2026-12-23",
            "2026-12-24",
            "2026-12-25",
            "2026-12-26",
            "2026-12-27",
        ]
        for shift_id in [day["id"], evening["id"]]
    ]
    save_availability(owner_client, token, first, "1111", all_keys)
    save_availability(owner_client, token, second, "2222", all_keys)

    manual = add_assignment(
        owner_client, week["id"], "2026-12-21", day["id"], first["id"]
    )
    assert manual.status_code == 200
    existing_id = manual.json()["draft_assignments"][0]["id"]

    generated = owner_client.post(
        f"/api/v1/weeks/{week['id']}/schedule/generate",
        json={"mode": "fill_gaps"},
    )
    assert generated.status_code == 200
    body = generated.json()
    assignment_ids = {item["id"] for item in body["draft_assignments"]}
    assert existing_id in assignment_ids
    assert len(body["draft_assignments"]) == 3
    assert body["validation"]["employee_minutes"]
    assert body["validation"]["blocking_errors"] == []
    assert body["validation"]["warnings"] == []


def test_generate_replace_rebuilds_the_entire_draft(owner_client):
    shift = create_shift(owner_client)
    first = create_employee(owner_client, "甲", "1111")
    week = create_week(owner_client)
    set_requirements(
        owner_client,
        week["id"],
        [{"work_date": "2026-12-21", "shift_template_id": shift["id"], "required_count": 1}],
    )
    token = open_token(owner_client, week["id"])
    save_availability(
        owner_client, token, first, "1111", [("2026-12-21", shift["id"])]
    )
    old_id = add_assignment(
        owner_client, week["id"], "2026-12-21", shift["id"], first["id"]
    ).json()["draft_assignments"][0]["id"]

    replaced = owner_client.post(
        f"/api/v1/weeks/{week['id']}/schedule/generate",
        json={"mode": "replace"},
    )
    assert replaced.status_code == 200
    assert old_id not in {
        item["id"] for item in replaced.json()["draft_assignments"]
    }
    assert len(replaced.json()["draft_assignments"]) == 1


def test_add_overlap_and_duplicate_are_blocked_but_warning_is_saved(owner_client):
    overnight = create_shift(
        owner_client,
        "跨午夜",
        "22:00:00",
        "02:00:00",
        1,
        crosses=True,
    )
    early = create_shift(owner_client, "凌晨班", "00:00:00", "08:00:00", 2)
    day = create_shift(owner_client, "白班", "08:00:00", "16:00:00", 3)
    worker = create_employee(owner_client, "甲", "1111")
    unavailable = create_employee(owner_client, "乙", "2222")
    week = create_week(owner_client)
    set_requirements(
        owner_client,
        week["id"],
        [
            {"work_date": "2026-12-21", "shift_template_id": overnight["id"], "required_count": 1},
            {"work_date": "2026-12-22", "shift_template_id": early["id"], "required_count": 1},
            {"work_date": "2026-12-22", "shift_template_id": day["id"], "required_count": 1},
        ],
    )
    token = open_token(owner_client, week["id"])
    save_availability(
        owner_client,
        token,
        worker,
        "1111",
        [("2026-12-21", overnight["id"]), ("2026-12-22", early["id"])],
    )

    first = add_assignment(
        owner_client, week["id"], "2026-12-21", overnight["id"], worker["id"]
    )
    assert first.status_code == 200

    overlap = add_assignment(
        owner_client, week["id"], "2026-12-22", early["id"], worker["id"]
    )
    assert overlap.status_code == 409
    assert overlap.json()["code"] == "OVERLAPPING_ASSIGNMENT"

    duplicate = add_assignment(
        owner_client, week["id"], "2026-12-21", overnight["id"], worker["id"]
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "DUPLICATE_ASSIGNMENT"

    warned = add_assignment(
        owner_client, week["id"], "2026-12-22", day["id"], unavailable["id"]
    )
    assert warned.status_code == 200
    assert "UNAVAILABLE_OR_UNSUBMITTED" in warning_codes(warned.json())

    after = owner_client.get(f"/api/v1/weeks/{week['id']}").json()
    assert len(after["draft_assignments"]) == 2


def test_assignment_validation_remove_and_cross_store_isolation(
    owner_client, session_factory
):
    shift = create_shift(owner_client)
    worker = create_employee(owner_client, "甲", "1111")
    week = create_week(owner_client)
    set_requirements(
        owner_client,
        week["id"],
        [{"work_date": "2026-12-21", "shift_template_id": shift["id"], "required_count": 1}],
    )
    token = open_token(owner_client, week["id"])
    save_availability(
        owner_client, token, worker, "1111", [("2026-12-21", shift["id"])]
    )

    outside = add_assignment(
        owner_client, week["id"], "2026-12-28", shift["id"], worker["id"]
    )
    assert outside.status_code == 422
    assert outside.json()["code"] == "WORK_DATE_OUTSIDE_WEEK"

    missing_employee = add_assignment(
        owner_client, week["id"], "2026-12-21", shift["id"], 99999
    )
    assert missing_employee.status_code == 404
    assert missing_employee.json()["code"] == "EMPLOYEE_NOT_FOUND"

    created = add_assignment(
        owner_client, week["id"], "2026-12-21", shift["id"], worker["id"]
    ).json()
    assignment_id = created["draft_assignments"][0]["id"]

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
        assert other_owner.post(
            f"/api/v1/weeks/{week['id']}/schedule/generate",
            json={"mode": "replace"},
        ).status_code == 404
        assert add_assignment(
            other_owner, week["id"], "2026-12-21", shift["id"], worker["id"]
        ).status_code == 404
        assert other_owner.delete(
            f"/api/v1/weeks/{week['id']}/assignments/{assignment_id}"
        ).status_code == 404

    removed = owner_client.delete(
        f"/api/v1/weeks/{week['id']}/assignments/{assignment_id}"
    )
    assert removed.status_code == 204
    missing_delete = owner_client.delete(
        f"/api/v1/weeks/{week['id']}/assignments/{assignment_id}"
    )
    assert missing_delete.status_code == 404
    assert owner_client.get(f"/api/v1/weeks/{week['id']}").json()[
        "draft_assignments"
    ] == []
