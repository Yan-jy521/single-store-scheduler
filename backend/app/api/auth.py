from fastapi import APIRouter, Cookie, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import SESSION_COOKIE, get_current_manager
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.rate_limit import (
    AttemptLimiter,
    get_attempt_limiter,
    get_registration_limiter,
)
from app.models import Manager, Store
from app.schemas.auth import (
    LoginRequest,
    ManagerMe,
    RegisterRequest,
    StoreOut,
    StoreUpdateRequest,
)
from app.services.auth import (
    authenticate_manager,
    create_session,
    register_manager,
    revoke_session,
    update_store_name,
)

router = APIRouter(prefix="/api/v1", tags=["auth"])


def _set_session_cookie(response: Response, raw_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=SESSION_COOKIE,
        value=raw_token,
        max_age=7 * 24 * 60 * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


def _manager_me(manager: Manager, store: Store) -> ManagerMe:
    return ManagerMe(
        manager_id=manager.id,
        username=manager.username,
        store_id=store.id,
        store_name=store.name,
    )


@router.post("/auth/register", response_model=ManagerMe, status_code=201)
def register(
    body: RegisterRequest,
    response: Response,
    request: Request,
    session: Session = Depends(get_db),
    limiter: AttemptLimiter = Depends(get_registration_limiter),
) -> ManagerMe:
    client_ip = request.client.host if request.client else "unknown"
    limiter_key = f"register:{client_ip}"
    if not limiter.allow(limiter_key):
        raise AppError(429, "RATE_LIMITED", "注册尝试次数过多，请稍后再试")
    limiter.record_failure(limiter_key)
    result = register_manager(
        session,
        body.invite_code,
        body.username,
        body.password,
        body.store_name,
        require_invite=get_settings().require_invite,
    )
    raw_token, _ = create_session(session, result.manager.id)
    _set_session_cookie(response, raw_token)
    return _manager_me(result.manager, result.store)


@router.get("/auth/config")
def auth_config() -> dict[str, bool]:
    return {"require_invite": get_settings().require_invite}


@router.post("/auth/login", response_model=ManagerMe)
def login(
    body: LoginRequest,
    response: Response,
    request: Request,
    session: Session = Depends(get_db),
    limiter: AttemptLimiter = Depends(get_attempt_limiter),
) -> ManagerMe:
    client_ip = request.client.host if request.client else "unknown"
    limiter_key = f"login:{body.username.strip().casefold()}:{client_ip}"
    if not limiter.allow(limiter_key):
        raise AppError(429, "RATE_LIMITED", "登录尝试次数过多，请稍后再试")
    try:
        manager = authenticate_manager(session, body.username, body.password)
    except AppError as exc:
        if exc.code == "INVALID_CREDENTIALS":
            limiter.record_failure(limiter_key)
        raise
    limiter.clear(limiter_key)
    store = session.get(Store, manager.store_id)
    assert store is not None
    raw_token, _ = create_session(session, manager.id)
    _set_session_cookie(response, raw_token)
    return _manager_me(manager, store)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    manager_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
    session: Session = Depends(get_db),
) -> Response:
    if manager_session:
        revoke_session(session, manager_session)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    settings = get_settings()
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )
    return response


@router.get("/me", response_model=ManagerMe)
def me(
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> ManagerMe:
    store = session.get(Store, manager.store_id)
    assert store is not None
    return _manager_me(manager, store)


@router.patch("/store", response_model=StoreOut)
def update_store(
    body: StoreUpdateRequest,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> Store:
    return update_store_name(session, manager.store_id, body.name)
