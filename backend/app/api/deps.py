from fastapi import Cookie, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError
from app.models import Manager
from app.services.auth import get_manager_for_session

SESSION_COOKIE = "manager_session"


def get_current_manager(
    manager_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
    session: Session = Depends(get_db),
) -> Manager:
    if not manager_session:
        raise AppError(401, "AUTH_REQUIRED", "请先登录")
    manager = get_manager_for_session(session, manager_session)
    if manager is None:
        raise AppError(401, "AUTH_REQUIRED", "登录已失效")
    return manager
