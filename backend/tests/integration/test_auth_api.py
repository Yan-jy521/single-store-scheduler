from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import hash_token
from app.core.rate_limit import get_attempt_limiter
from app.core.rate_limit import (
    AttemptLimiter,
    get_registration_limiter,
)
from app.core.config import Settings
from app.main import app
from app.models import Manager, ManagerSession, PilotInvite, Store


@pytest.fixture(autouse=True)
def clear_login_limiter():
    limiter = get_attempt_limiter()
    limiter.reset()
    yield
    limiter.reset()


def seed_invite(session_factory, code: str = "INVITE-ONE"):
    with session_factory() as session:
        invite = PilotInvite(code_hash=hash_token(code), note="pytest")
        session.add(invite)
        session.commit()
        return invite.id


def register_payload(code: str, username: str = "owner1", store_name: str = "转角奶茶"):
    return {
        "invite_code": code,
        "username": username,
        "password": "StrongPass123!",
        "store_name": store_name,
    }


def test_register_consumes_invite_and_me_uses_cookie(
    api_client, session_factory, monkeypatch
):
    monkeypatch.setattr(
        "app.api.auth.get_settings",
        lambda: Settings(require_invite=True),
    )
    invite_id = seed_invite(session_factory)

    response = api_client.post("/api/v1/auth/register", json=register_payload("INVITE-ONE"))

    assert response.status_code == 201
    assert response.cookies["manager_session"]
    assert api_client.get("/api/v1/me").json()["store_name"] == "转角奶茶"

    second = api_client.post(
        "/api/v1/auth/register",
        json=register_payload("INVITE-ONE", username="owner2"),
    )
    assert second.status_code == 409
    assert second.json()["code"] == "INVITE_INVALID"

    with session_factory() as session:
        invite = session.get(PilotInvite, invite_id)
        assert invite.used_at is not None
        manager_session = session.scalar(select(ManagerSession))
        assert manager_session.token_hash != response.cookies["manager_session"]
        assert len(manager_session.token_hash) == 64
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        assert timedelta(days=6, hours=23) < (
            manager_session.expires_at - now
        ) <= timedelta(days=7)


def test_open_registration_creates_store_without_invite(api_client):
    response = api_client.post(
        "/api/v1/auth/register",
        json={
            "username": "open_owner",
            "password": "StrongPass123!",
            "store_name": "开放注册门店",
        },
    )
    assert response.status_code == 201
    assert api_client.get("/api/v1/me").json()["store_name"] == "开放注册门店"


def test_auth_config_reports_open_registration_default(api_client):
    response = api_client.get("/api/v1/auth/config")
    assert response.status_code == 200
    assert response.json() == {"require_invite": False}


def test_invite_required_mode_rejects_missing_and_accepts_valid(
    api_client, session_factory, monkeypatch
):
    seed_invite(session_factory, "CLOSED-INVITE")
    monkeypatch.setattr(
        "app.api.auth.get_settings",
        lambda: Settings(require_invite=True),
    )
    missing = api_client.post(
        "/api/v1/auth/register",
        json={
            "username": "closed_owner",
            "password": "StrongPass123!",
            "store_name": "封闭测试门店",
        },
    )
    assert missing.status_code == 409
    assert missing.json()["code"] == "INVITE_INVALID"

    accepted = api_client.post(
        "/api/v1/auth/register",
        json={
            "invite_code": "CLOSED-INVITE",
            "username": "closed_owner",
            "password": "StrongPass123!",
            "store_name": "封闭测试门店",
        },
    )
    assert accepted.status_code == 201


def test_registration_is_rate_limited_by_trusted_client_ip(
    api_client,
):
    from app.main import app

    original = app.dependency_overrides.get(get_registration_limiter)
    limiter = AttemptLimiter(
        max_failures=2,
        window_seconds=900,
    )
    app.dependency_overrides[get_registration_limiter] = lambda: limiter
    try:
        for index in range(2):
            response = api_client.post(
                "/api/v1/auth/register",
                json={
                    "username": f"rate_owner_{index}",
                    "password": "StrongPass123!",
                    "store_name": f"限流门店{index}",
                },
            )
            assert response.status_code == 201
        blocked = api_client.post(
            "/api/v1/auth/register",
            json={
                "username": "rate_owner_3",
                "password": "StrongPass123!",
                "store_name": "限流门店3",
            },
        )
        assert blocked.status_code == 429
        assert blocked.json()["code"] == "RATE_LIMITED"
    finally:
        if original is None:
            app.dependency_overrides.pop(get_registration_limiter, None)
        else:
            app.dependency_overrides[get_registration_limiter] = original


def test_cookie_is_http_only_and_same_site_lax(api_client, session_factory):
    seed_invite(session_factory)
    response = api_client.post("/api/v1/auth/register", json=register_payload("INVITE-ONE"))
    cookie_header = response.headers.get("set-cookie", "")
    assert "manager_session=" in cookie_header
    assert "HttpOnly" in cookie_header
    assert "SameSite=lax" in cookie_header
    assert "Path=/" in cookie_header


def test_duplicate_username_does_not_consume_second_invite(api_client, session_factory):
    seed_invite(session_factory, "INVITE-ONE")
    seed_invite(session_factory, "INVITE-TWO")
    assert api_client.post(
        "/api/v1/auth/register", json=register_payload("INVITE-ONE")
    ).status_code == 201

    duplicate = api_client.post(
        "/api/v1/auth/register", json=register_payload("INVITE-TWO")
    )

    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "USERNAME_TAKEN"
    with session_factory() as session:
        invite = session.scalar(
            select(PilotInvite).where(PilotInvite.code_hash == hash_token("INVITE-TWO"))
        )
        assert invite.used_at is None


def test_login_logout_and_wrong_password(api_client, session_factory):
    seed_invite(session_factory)
    api_client.post("/api/v1/auth/register", json=register_payload("INVITE-ONE"))
    assert api_client.post("/api/v1/auth/logout").status_code == 204
    assert api_client.get("/api/v1/me").status_code == 401

    wrong = api_client.post(
        "/api/v1/auth/login",
        json={"username": "owner1", "password": "wrong-password"},
    )
    assert wrong.status_code == 401
    assert wrong.json()["code"] == "INVALID_CREDENTIALS"

    login = api_client.post(
        "/api/v1/auth/login",
        json={"username": "owner1", "password": "StrongPass123!"},
    )
    assert login.status_code == 200
    assert api_client.get("/api/v1/me").status_code == 200


def test_login_is_rate_limited_after_five_failures(api_client, session_factory):
    seed_invite(session_factory)
    api_client.post("/api/v1/auth/register", json=register_payload("INVITE-ONE"))
    api_client.post("/api/v1/auth/logout")

    for _ in range(5):
        response = api_client.post(
            "/api/v1/auth/login",
            json={"username": "owner1", "password": "wrong-password"},
        )
        assert response.status_code == 401

    blocked = api_client.post(
        "/api/v1/auth/login",
        json={"username": "owner1", "password": "StrongPass123!"},
    )
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "RATE_LIMITED"

    other_account = api_client.post(
        "/api/v1/auth/login",
        json={"username": "someone-else", "password": "wrong-password"},
    )
    assert other_account.status_code == 401


def test_successful_login_clears_accumulated_failures(api_client, session_factory):
    seed_invite(session_factory)
    api_client.post("/api/v1/auth/register", json=register_payload("INVITE-ONE"))
    api_client.post("/api/v1/auth/logout")

    for _ in range(4):
        assert api_client.post(
            "/api/v1/auth/login",
            json={"username": "owner1", "password": "wrong-password"},
        ).status_code == 401
    assert api_client.post(
        "/api/v1/auth/login",
        json={"username": "owner1", "password": "StrongPass123!"},
    ).status_code == 200
    api_client.post("/api/v1/auth/logout")

    for _ in range(4):
        assert api_client.post(
            "/api/v1/auth/login",
            json={"username": "owner1", "password": "wrong-password"},
        ).status_code == 401
    assert api_client.post(
        "/api/v1/auth/login",
        json={"username": "owner1", "password": "wrong-password"},
    ).status_code == 401
    assert api_client.post(
        "/api/v1/auth/login",
        json={"username": "owner1", "password": "StrongPass123!"},
    ).status_code == 429


def test_store_updates_are_isolated_between_managers(api_client, session_factory):
    seed_invite(session_factory, "INVITE-A")
    seed_invite(session_factory, "INVITE-B")

    with TestClient(app) as owner_a:
        assert owner_a.post(
            "/api/v1/auth/register",
            json=register_payload("INVITE-A", username="owner-a", store_name="A 店"),
        ).status_code == 201
        with TestClient(app) as owner_b:
            assert owner_b.post(
                "/api/v1/auth/register",
                json=register_payload("INVITE-B", username="owner-b", store_name="B 店"),
            ).status_code == 201
            assert owner_a.patch("/api/v1/store", json={"name": "A 新店"}).status_code == 200
            assert owner_b.patch("/api/v1/store", json={"name": "B 新店"}).status_code == 200
            assert owner_a.get("/api/v1/me").json()["store_name"] == "A 新店"
            assert owner_b.get("/api/v1/me").json()["store_name"] == "B 新店"

    with session_factory() as session:
        assert set(session.scalars(select(Manager.username))) == {"owner-a", "owner-b"}
        assert set(session.scalars(select(Store.name))) == {"A 新店", "B 新店"}
