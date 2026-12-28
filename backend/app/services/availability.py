from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.rate_limit import AttemptLimiter
from app.core.security import generate_token, verify_secret
from app.domain.shifts import validate_shift_definition
from app.models import (
    AvailabilityResponse,
    Employee,
    ScheduleWeek,
    ShiftTemplate,
    Store,
)
from app.schemas.public_availability import (
    AvailabilityForm,
    AvailabilitySlotOut,
    AvailabilitySubmissionOut,
    PublicAvailabilityMeta,
    PublicEmployeeOut,
    PublicShiftOut,
)
from app.schemas.weeks import WeekWorkspaceOut
from app.services.weeks import get_week_workspace


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def _week_for_manager(
    session: Session, week_id: int, *, for_update: bool = False
) -> ScheduleWeek:
    query = select(ScheduleWeek).where(ScheduleWeek.id == week_id)
    if for_update:
        query = query.with_for_update()
    week = session.scalar(query)
    if week is None:
        raise AppError(404, "WEEK_NOT_FOUND", "排班周不存在")
    return week


def _week_for_token(
    session: Session, token: str, *, for_update: bool = False
) -> ScheduleWeek:
    query = select(ScheduleWeek).where(
        ScheduleWeek.availability_token == token
    )
    if for_update:
        query = query.with_for_update()
    week = session.scalar(query)
    if week is None:
        raise AppError(404, "PUBLIC_LINK_NOT_FOUND", "链接无效或已失效")
    return week


def _active_shifts(session: Session, store_id: int) -> list[ShiftTemplate]:
    return list(
        session.scalars(
            select(ShiftTemplate)
            .where(
                ShiftTemplate.store_id == store_id,
                ShiftTemplate.is_active.is_(True),
            )
            .order_by(ShiftTemplate.sort_order, ShiftTemplate.id)
        )
    )


def _active_employees(session: Session, store_id: int) -> list[Employee]:
    return list(
        session.scalars(
            select(Employee)
            .where(
                Employee.store_id == store_id,
                Employee.is_active.is_(True),
            )
            .order_by(Employee.id)
        )
    )


def _public_shift(shift: ShiftTemplate) -> PublicShiftOut:
    return PublicShiftOut(
        id=shift.id,
        name=shift.name,
        start_time=shift.start_time,
        end_time=shift.end_time,
        crosses_midnight=shift.crosses_midnight,
        duration_minutes=validate_shift_definition(
            shift.start_time, shift.end_time, shift.crosses_midnight
        ),
    )


def _empty_grid(
    week: ScheduleWeek, shifts: list[ShiftTemplate]
) -> dict[tuple[date, int], bool]:
    return {
        (week.week_start + timedelta(days=offset), shift.id): False
        for offset in range(7)
        for shift in shifts
    }


def _apply_existing_slots(
    grid: dict[tuple[date, int], bool], slots_json: list[dict] | None
) -> None:
    if not slots_json:
        return
    for item in slots_json:
        try:
            key = (date.fromisoformat(item["date"]), int(item["shift_template_id"]))
        except (KeyError, TypeError, ValueError):
            continue
        if key in grid:
            grid[key] = bool(item.get("available", False))


def _grid_out(
    grid: dict[tuple[date, int], bool],
    shifts: list[ShiftTemplate],
) -> list[AvailabilitySlotOut]:
    order = {shift.id: index for index, shift in enumerate(shifts)}
    keys = sorted(grid, key=lambda key: (key[0], order[key[1]]))
    return [
        AvailabilitySlotOut(
            date=work_date,
            shift_template_id=shift_id,
            available=grid[(work_date, shift_id)],
        )
        for work_date, shift_id in keys
    ]


def open_collection(session: Session, week_id: int) -> WeekWorkspaceOut:
    week = _week_for_manager(session, week_id, for_update=True)
    if not week.availability_token:
        week.availability_token = generate_token()
    week.collection_status = "open"
    week.updated_at = _utcnow_naive()
    session.commit()
    return get_week_workspace(session, week_id)


def lock_collection(session: Session, week_id: int) -> WeekWorkspaceOut:
    week = _week_for_manager(session, week_id, for_update=True)
    week.collection_status = "locked"
    week.updated_at = _utcnow_naive()
    session.commit()
    return get_week_workspace(session, week_id)


def reset_availability_token(session: Session, week_id: int) -> WeekWorkspaceOut:
    week = _week_for_manager(session, week_id, for_update=True)
    week.availability_token = generate_token()
    week.updated_at = _utcnow_naive()
    session.commit()
    return get_week_workspace(session, week_id)


def get_public_availability(
    session: Session, token: str
) -> PublicAvailabilityMeta:
    week = _week_for_token(session, token)
    store = session.get(Store, week.store_id)
    assert store is not None
    shifts = _active_shifts(session, week.store_id)
    employees = _active_employees(session, week.store_id)
    return PublicAvailabilityMeta(
        store_name=store.name,
        week_start=week.week_start,
        week_end=week.week_start + timedelta(days=6),
        locked=week.collection_status == "locked",
        shifts=[_public_shift(shift) for shift in shifts],
        employees=[
            PublicEmployeeOut(id=employee.id, display_name=employee.display_name)
            for employee in employees
        ],
    )


def _limiter_key(week: ScheduleWeek, employee_id: int, client_ip: str) -> str:
    return f"{week.id}:{employee_id}:{client_ip}"


def _verify_employee(
    session: Session,
    week: ScheduleWeek,
    employee_id: int,
    personal_code: str,
    client_ip: str,
    limiter: AttemptLimiter,
) -> Employee:
    key = _limiter_key(week, employee_id, client_ip)
    if not limiter.allow(key):
        raise AppError(429, "RATE_LIMITED", "尝试次数过多，请稍后再试")
    employee = session.scalar(
        select(Employee).where(
            Employee.id == employee_id,
            Employee.store_id == week.store_id,
            Employee.is_active.is_(True),
        )
    )
    if employee is None or not verify_secret(personal_code, employee.personal_code_hash):
        limiter.record_failure(key)
        raise AppError(401, "INVALID_EMPLOYEE_CODE", "姓名或个人码错误")
    limiter.clear(key)
    return employee


def load_availability(
    session: Session,
    token: str,
    employee_id: int,
    personal_code: str,
    client_ip: str,
    limiter: AttemptLimiter,
) -> AvailabilityForm:
    week = _week_for_token(session, token)
    store = session.get(Store, week.store_id)
    assert store is not None
    shifts = _active_shifts(session, week.store_id)
    employee = _verify_employee(
        session, week, employee_id, personal_code, client_ip, limiter
    )
    response = session.scalar(
        select(AvailabilityResponse).where(
            AvailabilityResponse.week_id == week.id,
            AvailabilityResponse.employee_id == employee.id,
        )
    )
    grid = _empty_grid(week, shifts)
    if response is not None:
        _apply_existing_slots(grid, response.slots_json)
    return AvailabilityForm(
        store_name=store.name,
        week_start=week.week_start,
        week_end=week.week_start + timedelta(days=6),
        locked=week.collection_status == "locked",
        employee_id=employee.id,
        display_name=employee.display_name,
        shifts=[_public_shift(shift) for shift in shifts],
        slots=_grid_out(grid, shifts),
        submitted=response is not None,
        submitted_at=response.submitted_at if response is not None else None,
    )


def save_availability(
    session: Session,
    token: str,
    employee_id: int,
    personal_code: str,
    slots: list[dict],
    client_ip: str,
    limiter: AttemptLimiter,
) -> AvailabilitySubmissionOut:
    week = _week_for_token(session, token, for_update=True)
    shifts = _active_shifts(session, week.store_id)
    employee = _verify_employee(
        session, week, employee_id, personal_code, client_ip, limiter
    )
    if week.collection_status == "locked":
        raise AppError(409, "COLLECTION_LOCKED", "可用时间收集已锁定")

    active_shift_ids = {shift.id for shift in shifts}
    week_end = week.week_start + timedelta(days=6)
    grid = _empty_grid(week, shifts)
    seen: set[tuple[date, int]] = set()
    for slot in slots:
        work_date = slot["date"]
        shift_id = slot["shift_template_id"]
        if not (week.week_start <= work_date <= week_end) or shift_id not in active_shift_ids:
            raise AppError(422, "INVALID_AVAILABILITY_SLOT", "可用时间包含无效时段")
        key = (work_date, shift_id)
        if key in seen:
            raise AppError(422, "DUPLICATE_AVAILABILITY_SLOT", "可用时间时段重复")
        seen.add(key)
        grid[key] = bool(slot["available"])

    serialized_slots = [
        {
            "date": work_date.isoformat(),
            "shift_template_id": shift_id,
            "available": grid[(work_date, shift_id)],
        }
        for work_date, shift_id in sorted(
            grid,
            key=lambda key: (
                key[0],
                {shift.id: index for index, shift in enumerate(shifts)}[key[1]],
            ),
        )
    ]
    now = _utcnow_naive()
    response = session.scalar(
        select(AvailabilityResponse).where(
            AvailabilityResponse.week_id == week.id,
            AvailabilityResponse.employee_id == employee.id,
        )
    )
    if response is None:
        response = AvailabilityResponse(
            week_id=week.id,
            employee_id=employee.id,
            slots_json=serialized_slots,
            submitted_at=now,
        )
        session.add(response)
    else:
        response.slots_json = serialized_slots
        response.submitted_at = now
    session.commit()
    return AvailabilitySubmissionOut(
        employee_id=employee.id,
        display_name=employee.display_name,
        submitted_at=now,
        slots=_grid_out(grid, shifts),
    )
