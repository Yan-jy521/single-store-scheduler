import os
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def test_database_url() -> str:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is required for integration tests")
    return url


@pytest.fixture(scope="session")
def migrated_engine(test_database_url: str):
    engine = create_engine(test_database_url, pool_pre_ping=True)
    with engine.begin() as connection:
        connection.execute(text("SET FOREIGN_KEY_CHECKS=0"))
        for table_name in inspect(engine).get_table_names():
            connection.execute(text(f"DROP TABLE `{table_name}`"))
        connection.execute(text("SET FOREIGN_KEY_CHECKS=1"))

    env = os.environ.copy()
    env["DATABASE_URL"] = test_database_url
    subprocess.run(
        ["alembic", "upgrade", "head"],
        cwd=BACKEND_ROOT,
        env=env,
        check=True,
    )
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(migrated_engine):
    connection = migrated_engine.connect()
    transaction = connection.begin()
    session_factory = sessionmaker(bind=connection, expire_on_commit=False)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()


@pytest.fixture
def session_factory(migrated_engine):
    factory = sessionmaker(bind=migrated_engine, expire_on_commit=False, class_=Session)
    with migrated_engine.begin() as connection:
        connection.execute(text("SET FOREIGN_KEY_CHECKS=0"))
        for table_name in inspect(migrated_engine).get_table_names():
            if table_name != "alembic_version":
                connection.execute(text(f"TRUNCATE TABLE `{table_name}`"))
        connection.execute(text("SET FOREIGN_KEY_CHECKS=1"))
    yield factory
    with migrated_engine.begin() as connection:
        connection.execute(text("SET FOREIGN_KEY_CHECKS=0"))
        for table_name in inspect(migrated_engine).get_table_names():
            if table_name != "alembic_version":
                connection.execute(text(f"TRUNCATE TABLE `{table_name}`"))
        connection.execute(text("SET FOREIGN_KEY_CHECKS=1"))


@pytest.fixture
def api_client(session_factory):
    from app.core.database import get_db
    from app.core.rate_limit import get_attempt_limiter, get_registration_limiter
    from app.main import app

    get_attempt_limiter().reset()
    get_registration_limiter().reset()

    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
def owner_client(api_client, session_factory):
    from app.core.security import hash_token
    from app.models import PilotInvite

    with session_factory() as session:
        session.add(PilotInvite(code_hash=hash_token("OWNER-INVITE"), note="owner fixture"))
        session.commit()
    response = api_client.post(
        "/api/v1/auth/register",
        json={
            "invite_code": "OWNER-INVITE",
            "username": "owner",
            "password": "StrongPass123!",
            "store_name": "测试门店",
        },
    )
    assert response.status_code == 201
    return api_client
