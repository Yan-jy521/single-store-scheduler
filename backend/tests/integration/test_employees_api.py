from fastapi.testclient import TestClient

from app.core.security import hash_token
from app.main import app
from app.models import PilotInvite


def create_employee(client, name, code, max_weekly_hours=None):
    payload = {"display_name": name, "personal_code": code}
    if max_weekly_hours is not None:
        payload["max_weekly_hours"] = max_weekly_hours
    return client.post("/api/v1/employees", json=payload)


def test_employee_normalization_code_reset_and_private_fields(owner_client):
    first = create_employee(owner_client, "小王  A", "1234", 40)
    assert first.status_code == 201
    body = first.json()
    assert body["display_name"] == "小王 A"
    assert body["max_weekly_hours"] == 40
    assert "personal_code" not in body
    assert "personal_code_hash" not in body

    duplicate = create_employee(owner_client, " 小王 A ", "5678")
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "DISPLAY_NAME_TAKEN"

    duplicate_code = create_employee(owner_client, "小李", "1234")
    assert duplicate_code.status_code == 409
    assert duplicate_code.json()["code"] == "PERSONAL_CODE_TAKEN"

    employee_id = body["id"]
    reset = owner_client.post(
        f"/api/v1/employees/{employee_id}/reset-code",
        json={"personal_code": "4321"},
    )
    assert reset.status_code == 200

    updated = owner_client.patch(
        f"/api/v1/employees/{employee_id}",
        json={"display_name": " 小王 B ", "max_weekly_hours": 32},
    )
    assert updated.status_code == 200
    assert updated.json()["display_name"] == "小王 B"
    assert updated.json()["max_weekly_hours"] == 32


def test_employee_validation_errors(owner_client):
    assert create_employee(owner_client, "", "1234").status_code == 422
    assert create_employee(owner_client, "甲", "123").status_code == 422
    assert create_employee(owner_client, "乙", "abcd").status_code == 422
    assert create_employee(owner_client, "丙", "1234", 0).status_code == 422
    assert create_employee(owner_client, "丙", "1234", 81).status_code == 422


def test_display_name_uniqueness_is_case_sensitive_after_space_normalization(owner_client):
    assert create_employee(owner_client, "Amy", "1111").status_code == 201
    assert create_employee(owner_client, "amy", "2222").status_code == 201


def test_active_cap_and_replacement_without_reusing_inactive_code(owner_client):
    created_ids = []
    for index in range(25):
        response = create_employee(owner_client, f"员工{index + 1}", f"{1000 + index}")
        assert response.status_code == 201
        created_ids.append(response.json()["id"])

    blocked = create_employee(owner_client, "第 26 人", "9876")
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "EMPLOYEE_LIMIT"

    assert owner_client.post(
        f"/api/v1/employees/{created_ids[0]}/deactivate"
    ).status_code == 200
    assert create_employee(owner_client, "替补员工", "1000").status_code == 409
    assert create_employee(owner_client, "替补员工", "9876").status_code == 201


def test_employee_cross_store_isolation(owner_client, session_factory):
    first = create_employee(owner_client, "甲", "1234").json()
    with session_factory() as session:
        session.add(PilotInvite(code_hash=hash_token("OTHER-INVITE"), note="other"))
        session.commit()

    with TestClient(app) as other_owner:
        register = other_owner.post(
            "/api/v1/auth/register",
            json={
                "invite_code": "OTHER-INVITE",
                "username": "other",
                "password": "StrongPass123!",
                "store_name": "另一家店",
            },
        )
        assert register.status_code == 201
        assert other_owner.get("/api/v1/employees").json() == []
        assert other_owner.patch(
            f"/api/v1/employees/{first['id']}", json={"display_name": "越权"}
        ).status_code == 404
        assert other_owner.post(
            f"/api/v1/employees/{first['id']}/reset-code",
            json={"personal_code": "9999"},
        ).status_code == 404
