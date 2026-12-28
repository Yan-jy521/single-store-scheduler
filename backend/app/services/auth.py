from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import (
    generate_token,
    hash_secret,
    hash_token,
    verify_secret,
)
from app.models import Manager, ManagerSession, PilotInvite, Store

SESSION_DAYS = 7


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


@dataclass(frozen=True)
class AuthResult:
    manager: Manager
    store: Store


def register_manager(
    session: Session,
    invite_code: str | None,
    username: str,
    password: str,
    store_name: str,
    require_invite: bool = False,
) -> AuthResult:
    password_hash = hash_secret(password)
    normalized_username = username.strip()
    normalized_store_name = store_name.strip()

    try:
        invite = None
        if require_invite:
            if not invite_code:
                raise AppError(409, "INVITE_INVALID", "邀请码无效或已使用")
            invite = session.scalar(
                select(PilotInvite)
                .where(PilotInvite.code_hash == hash_token(invite_code))
                .with_for_update()
            )
            if invite is None or invite.used_at is not None:
                raise AppError(409, "INVITE_INVALID", "邀请码无效或已使用")

        existing = session.scalar(
            select(Manager.id).where(Manager.username == normalized_username)
        )
        if existing is not None:
            raise AppError(409, "USERNAME_TAKEN", "登录账号已存在")

        store = Store(name=normalized_store_name)
        manager = Manager(
            store_id=0,
            username=normalized_username,
            password_hash=password_hash,
        )
        if invite is not None:
            invite.used_at = _utcnow_naive()
        session.add(store)
        session.flush()
        manager.store_id = store.id
        session.add(manager)
        session.flush()
        session.commit()
        return AuthResult(manager=manager, store=store)
    except AppError:
        session.rollback()
        raise
    except IntegrityError as exc:
        session.rollback()
        raise AppError(409, "USERNAME_TAKEN", "登录账号已存在") from exc


def authenticate_manager(session: Session, username: str, password: str) -> Manager:
    manager = session.scalar(
        select(Manager).where(Manager.username == username.strip())
    )
    if manager is None or not verify_secret(password, manager.password_hash):
        raise AppError(401, "INVALID_CREDENTIALS", "账号或密码错误")
    return manager


def create_session(
    session: Session, manager_id: int
) -> tuple[str, ManagerSession]:
    raw_token = generate_token()
    now = _utcnow_naive()
    manager_session = ManagerSession(
        manager_id=manager_id,
        token_hash=hash_token(raw_token),
        expires_at=now + timedelta(days=SESSION_DAYS),
        created_at=now,
    )
    session.add(manager_session)
    session.commit()
    return raw_token, manager_session


def revoke_session(session: Session, raw_token: str) -> None:
    manager_session = session.scalar(
        select(ManagerSession).where(
            ManagerSession.token_hash == hash_token(raw_token)
        )
    )
    if manager_session is not None:
        session.delete(manager_session)
        session.commit()


def get_manager_for_session(session: Session, raw_token: str) -> Manager | None:
    manager_session = session.scalar(
        select(ManagerSession).where(
            ManagerSession.token_hash == hash_token(raw_token)
        )
    )
    if manager_session is None or manager_session.expires_at <= _utcnow_naive():
        return None
    return session.get(Manager, manager_session.manager_id)


def update_store_name(session: Session, store_id: int, name: str) -> Store:
    store = session.get(Store, store_id)
    if store is None:
        raise AppError(404, "STORE_NOT_FOUND", "门店不存在")
    store.name = name.strip()
    session.commit()
    return store
