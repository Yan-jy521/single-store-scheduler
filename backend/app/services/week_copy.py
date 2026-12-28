from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    DraftAssignment,
    Employee,
    PublishedSnapshot,
    ScheduleWeek,
    ShiftRequirement,
    ShiftTemplate,
)
from app.schemas.weeks import WeekWorkspaceOut
from app.services.weeks import get_week_workspace


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def copy_previous_published_week(
    session: Session, week_id: int
) -> WeekWorkspaceOut:
    target = session.scalar(
        select(ScheduleWeek)
        .where(ScheduleWeek.id == week_id)
        .with_for_update()
    )
    if target is None:
        raise AppError(404, "WEEK_NOT_FOUND", "排班周不存在")

    source = session.scalar(
        select(ScheduleWeek)
        .where(
            ScheduleWeek.store_id == target.store_id,
            ScheduleWeek.week_start < target.week_start,
            ScheduleWeek.published_version > 0,
        )
        .order_by(ScheduleWeek.week_start.desc())
        .limit(1)
    )
    snapshot = None
    if source is not None:
        snapshot = session.scalar(
            select(PublishedSnapshot).where(
                PublishedSnapshot.week_id == source.id,
                PublishedSnapshot.version == source.published_version,
            )
        )
    if source is None or snapshot is None:
        raise AppError(
            409,
            "NO_PREVIOUS_PUBLISHED_WEEK",
            "没有可复制的已发布周",
        )

    active_shift_ids = set(
        session.scalars(
            select(ShiftTemplate.id).where(
                ShiftTemplate.store_id == target.store_id,
                ShiftTemplate.is_active.is_(True),
            )
        )
    )
    active_employee_ids = set(
        session.scalars(
            select(Employee.id).where(
                Employee.store_id == target.store_id,
                Employee.is_active.is_(True),
            )
        )
    )

    requirement_rows: list[ShiftRequirement] = []
    assignment_rows: list[DraftAssignment] = []
    seen_requirements: set[tuple[date, int]] = set()
    seen_assignments: set[tuple[date, int, int]] = set()

    for day in snapshot.snapshot_json.get("days", []):
        try:
            source_date = date.fromisoformat(day["date"])
        except (KeyError, TypeError, ValueError):
            continue
        offset = (source_date - source.week_start).days
        if not 0 <= offset <= 6:
            continue
        target_date = target.week_start + timedelta(days=offset)

        for shift in day.get("shifts", []):
            shift_id = shift.get("shift_template_id")
            if shift_id not in active_shift_ids:
                continue
            requirement_key = (target_date, shift_id)
            if requirement_key not in seen_requirements:
                seen_requirements.add(requirement_key)
                requirement_rows.append(
                    ShiftRequirement(
                        week_id=target.id,
                        work_date=target_date,
                        shift_template_id=shift_id,
                        required_count=int(shift.get("required_count", 0)),
                    )
                )
            for employee in shift.get("employees", []):
                employee_id = employee.get("employee_id")
                if employee_id not in active_employee_ids:
                    continue
                assignment_key = (target_date, shift_id, employee_id)
                if assignment_key in seen_assignments:
                    continue
                seen_assignments.add(assignment_key)
                assignment_rows.append(
                    DraftAssignment(
                        week_id=target.id,
                        work_date=target_date,
                        shift_template_id=shift_id,
                        employee_id=employee_id,
                    )
                )

    session.query(DraftAssignment).filter(
        DraftAssignment.week_id == target.id
    ).delete(synchronize_session=False)
    session.query(ShiftRequirement).filter(
        ShiftRequirement.week_id == target.id
    ).delete(synchronize_session=False)
    session.add_all(requirement_rows)
    session.add_all(assignment_rows)
    target.draft_updated_at = _utcnow_naive()
    session.commit()
    return get_week_workspace(session, target.id)
