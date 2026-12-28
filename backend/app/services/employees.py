from collections.abc import Mapping
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import hash_secret, verify_secret
from app.models import Employee

MAX_ACTIVE_EMPLOYEES = 25
_MISSING = object()


def normalize_display_name(value: str) -> str:
    return " ".join(value.strip().split())


def _display_name_key(value: str) -> str:
    return normalize_display_name(value)


def _ensure_display_name_unique(
    session: Session, store_id: int, key: str, exclude_id: int | None = None
) -> None:
    query = select(Employee.id).where(
        Employee.store_id == store_id, Employee.display_name_key == key
    )
    if exclude_id is not None:
        query = query.where(Employee.id != exclude_id)
    if session.scalar(query) is not None:
        raise AppError(409, "DISPLAY_NAME_TAKEN", "员工显示名已存在")


def _ensure_personal_code_unique(
    session: Session, store_id: int, code: str, exclude_id: int | None = None
) -> None:
    query = select(Employee).where(Employee.store_id == store_id)
    if exclude_id is not None:
        query = query.where(Employee.id != exclude_id)
    for employee in session.scalars(query):
        if verify_secret(code, employee.personal_code_hash):
            raise AppError(409, "PERSONAL_CODE_TAKEN", "个人码已被使用")


def list_employees(
    session: Session, store_id: int, include_inactive: bool = False
) -> list[Employee]:
    query = select(Employee).where(Employee.store_id == store_id)
    if not include_inactive:
        query = query.where(Employee.is_active.is_(True))
    return list(session.scalars(query.order_by(Employee.id)))


def get_employee(session: Session, store_id: int, employee_id: int) -> Employee:
    employee = session.scalar(
        select(Employee).where(
            Employee.id == employee_id, Employee.store_id == store_id
        )
    )
    if employee is None:
        raise AppError(404, "EMPLOYEE_NOT_FOUND", "员工不存在")
    return employee


def create_employee(
    session: Session,
    store_id: int,
    display_name: str,
    personal_code: str,
    max_weekly_hours: int | None,
) -> Employee:
    active_count = session.scalar(
        select(func.count(Employee.id)).where(
            Employee.store_id == store_id, Employee.is_active.is_(True)
        )
    )
    if active_count >= MAX_ACTIVE_EMPLOYEES:
        raise AppError(409, "EMPLOYEE_LIMIT", "在职员工最多 25 人")

    normalized = normalize_display_name(display_name)
    key = _display_name_key(normalized)
    _ensure_display_name_unique(session, store_id, key)
    _ensure_personal_code_unique(session, store_id, personal_code)

    employee = Employee(
        store_id=store_id,
        display_name=normalized,
        display_name_key=key,
        personal_code_hash=hash_secret(personal_code),
        is_active=True,
        max_weekly_minutes=(
            max_weekly_hours * 60 if max_weekly_hours is not None else None
        ),
    )
    session.add(employee)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AppError(409, "DISPLAY_NAME_TAKEN", "员工显示名已存在") from exc
    session.refresh(employee)
    return employee


def update_employee(
    session: Session,
    store_id: int,
    employee_id: int,
    changes: Mapping[str, Any],
) -> Employee:
    employee = get_employee(session, store_id, employee_id)
    if "display_name" in changes and changes["display_name"] is not None:
        normalized = normalize_display_name(changes["display_name"])
        key = _display_name_key(normalized)
        _ensure_display_name_unique(session, store_id, key, employee_id)
        employee.display_name = normalized
        employee.display_name_key = key
    if "max_weekly_hours" in changes:
        value = changes["max_weekly_hours"]
        employee.max_weekly_minutes = value * 60 if value is not None else None
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AppError(409, "DISPLAY_NAME_TAKEN", "员工显示名已存在") from exc
    session.refresh(employee)
    return employee


def reset_personal_code(
    session: Session, store_id: int, employee_id: int, personal_code: str
) -> Employee:
    employee = get_employee(session, store_id, employee_id)
    _ensure_personal_code_unique(session, store_id, personal_code, employee_id)
    employee.personal_code_hash = hash_secret(personal_code)
    session.commit()
    session.refresh(employee)
    return employee


def set_employee_active(
    session: Session, store_id: int, employee_id: int, active: bool
) -> Employee:
    employee = get_employee(session, store_id, employee_id)
    if employee.is_active == active:
        return employee
    if active:
        active_count = session.scalar(
            select(func.count(Employee.id)).where(
                Employee.store_id == store_id, Employee.is_active.is_(True)
            )
        )
        if active_count >= MAX_ACTIVE_EMPLOYEES:
            raise AppError(409, "EMPLOYEE_LIMIT", "在职员工最多 25 人")
    employee.is_active = active
    session.commit()
    session.refresh(employee)
    return employee
