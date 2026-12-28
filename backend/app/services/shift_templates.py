from collections.abc import Mapping
from datetime import time
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.domain.shifts import validate_shift_definition
from app.models import ShiftTemplate

MAX_ACTIVE_SHIFTS = 10


def list_shift_templates(
    session: Session, store_id: int, include_inactive: bool = False
) -> list[ShiftTemplate]:
    query = select(ShiftTemplate).where(ShiftTemplate.store_id == store_id)
    if not include_inactive:
        query = query.where(ShiftTemplate.is_active.is_(True))
    return list(
        session.scalars(query.order_by(ShiftTemplate.sort_order, ShiftTemplate.id))
    )


def get_shift_template(
    session: Session, store_id: int, shift_template_id: int
) -> ShiftTemplate:
    shift = session.scalar(
        select(ShiftTemplate).where(
            ShiftTemplate.id == shift_template_id,
            ShiftTemplate.store_id == store_id,
        )
    )
    if shift is None:
        raise AppError(404, "SHIFT_NOT_FOUND", "班次模板不存在")
    return shift


def _validate_or_error(start: time, end: time, crosses_midnight: bool) -> int:
    try:
        return validate_shift_definition(start, end, crosses_midnight)
    except ValueError as exc:
        raise AppError(422, "INVALID_SHIFT_TIME", str(exc)) from exc


def create_shift_template(
    session: Session,
    store_id: int,
    name: str,
    start_time: time,
    end_time: time,
    crosses_midnight: bool,
    sort_order: int,
) -> ShiftTemplate:
    active_count = session.scalar(
        select(func.count(ShiftTemplate.id)).where(
            ShiftTemplate.store_id == store_id,
            ShiftTemplate.is_active.is_(True),
        )
    )
    if active_count >= MAX_ACTIVE_SHIFTS:
        raise AppError(409, "SHIFT_LIMIT", "启用的班次模板最多 10 个")
    _validate_or_error(start_time, end_time, crosses_midnight)
    shift = ShiftTemplate(
        store_id=store_id,
        name=name.strip(),
        start_time=start_time,
        end_time=end_time,
        crosses_midnight=crosses_midnight,
        sort_order=sort_order,
        is_active=True,
    )
    session.add(shift)
    session.commit()
    session.refresh(shift)
    return shift


def update_shift_template(
    session: Session,
    store_id: int,
    shift_template_id: int,
    changes: Mapping[str, Any],
) -> ShiftTemplate:
    shift = get_shift_template(session, store_id, shift_template_id)
    start = changes.get("start_time", shift.start_time) or shift.start_time
    end = changes.get("end_time", shift.end_time) or shift.end_time
    crosses = changes.get(
        "crosses_midnight", shift.crosses_midnight
    )
    _validate_or_error(start, end, bool(crosses))
    if "name" in changes and changes["name"] is not None:
        shift.name = changes["name"].strip()
    shift.start_time = start
    shift.end_time = end
    shift.crosses_midnight = bool(crosses)
    if "sort_order" in changes and changes["sort_order"] is not None:
        shift.sort_order = changes["sort_order"]
    session.commit()
    session.refresh(shift)
    return shift


def set_shift_template_active(
    session: Session, store_id: int, shift_template_id: int, active: bool
) -> ShiftTemplate:
    shift = get_shift_template(session, store_id, shift_template_id)
    if shift.is_active == active:
        return shift
    if active:
        active_count = session.scalar(
            select(func.count(ShiftTemplate.id)).where(
                ShiftTemplate.store_id == store_id,
                ShiftTemplate.is_active.is_(True),
            )
        )
        if active_count >= MAX_ACTIVE_SHIFTS:
            raise AppError(409, "SHIFT_LIMIT", "启用的班次模板最多 10 个")
    shift.is_active = active
    session.commit()
    session.refresh(shift)
    return shift
