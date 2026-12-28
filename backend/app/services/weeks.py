from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.domain.shifts import validate_shift_definition
from app.models import (
    AvailabilityResponse,
    DraftAssignment,
    Employee,
    ScheduleWeek,
    ShiftRequirement,
    ShiftTemplate,
    Store,
)
from app.schemas.auth import StoreOut
from app.schemas.shift_templates import ShiftTemplateOut
from app.schemas.weeks import (
    AvailabilityStatusOut,
    DraftAssignmentOut,
    RequirementOut,
    WeekOut,
    WeekSummary,
    WeekWorkspaceOut,
    WorkspaceEmployeeOut,
)


@dataclass(frozen=True)
class RequirementInput:
    work_date: date
    shift_template_id: int
    required_count: int


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def week_to_out(week: ScheduleWeek, is_dirty: bool = False) -> WeekOut:
    return WeekOut(
        id=week.id,
        week_start=week.week_start,
        collection_status=week.collection_status,
        availability_path=(
            f"/availability/{week.availability_token}"
            if week.availability_token
            else None
        ),
        schedule_path=(
            f"/s/{week.schedule_token}" if week.schedule_token else None
        ),
        published_version=week.published_version,
        published_at=week.published_at,
        draft_updated_at=week.draft_updated_at,
        is_dirty=is_dirty,
    )


def _employee_out(employee: Employee) -> WorkspaceEmployeeOut:
    return WorkspaceEmployeeOut(
        id=employee.id,
        display_name=employee.display_name,
        is_active=employee.is_active,
        max_weekly_hours=(
            employee.max_weekly_minutes // 60
            if employee.max_weekly_minutes is not None
            else None
        ),
    )


def _shift_out(shift: ShiftTemplate) -> ShiftTemplateOut:
    return ShiftTemplateOut(
        id=shift.id,
        name=shift.name,
        start_time=shift.start_time,
        end_time=shift.end_time,
        crosses_midnight=shift.crosses_midnight,
        is_active=shift.is_active,
        sort_order=shift.sort_order,
        duration_minutes=validate_shift_definition(
            shift.start_time, shift.end_time, shift.crosses_midnight
        ),
    )


def get_week(session: Session, store_id: int, week_id: int) -> ScheduleWeek:
    week = session.scalar(
        select(ScheduleWeek).where(
            ScheduleWeek.id == week_id, ScheduleWeek.store_id == store_id
        )
    )
    if week is None:
        raise AppError(404, "WEEK_NOT_FOUND", "排班周不存在")
    return week


def create_or_get_week(
    session: Session, store_id: int, week_start: date
) -> tuple[ScheduleWeek, bool]:
    if week_start.weekday() != 0:
        raise AppError(422, "WEEK_START_NOT_MONDAY", "排班周必须从周一开始")

    existing = session.scalar(
        select(ScheduleWeek).where(
            ScheduleWeek.store_id == store_id,
            ScheduleWeek.week_start == week_start,
        )
    )
    if existing is not None:
        return existing, False

    source_week = session.scalar(
        select(ScheduleWeek)
        .where(
            ScheduleWeek.store_id == store_id,
            ScheduleWeek.week_start < week_start,
        )
        .order_by(ScheduleWeek.week_start.desc())
        .limit(1)
    )
    week = ScheduleWeek(
        store_id=store_id,
        week_start=week_start,
        collection_status="open",
        published_version=0,
    )
    session.add(week)
    try:
        session.flush()
        if source_week is not None:
            rows = session.execute(
                select(ShiftRequirement, ShiftTemplate)
                .join(
                    ShiftTemplate,
                    ShiftTemplate.id == ShiftRequirement.shift_template_id,
                )
                .where(
                    ShiftRequirement.week_id == source_week.id,
                    ShiftTemplate.is_active.is_(True),
                )
            ).all()
            for requirement, shift in rows:
                offset = (requirement.work_date - source_week.week_start).days
                if 0 <= offset <= 6:
                    session.add(
                        ShiftRequirement(
                            week_id=week.id,
                            work_date=week_start + timedelta(days=offset),
                            shift_template_id=shift.id,
                            required_count=requirement.required_count,
                        )
                    )
        session.commit()
        session.refresh(week)
        return week, True
    except IntegrityError:
        session.rollback()
        existing = session.scalar(
            select(ScheduleWeek).where(
                ScheduleWeek.store_id == store_id,
                ScheduleWeek.week_start == week_start,
            )
        )
        if existing is None:
            raise
        return existing, False


def replace_requirements(
    session: Session,
    week_id: int,
    items: Sequence[RequirementInput],
) -> None:
    week = session.get(ScheduleWeek, week_id)
    if week is None:
        raise AppError(404, "WEEK_NOT_FOUND", "排班周不存在")

    week_end = week.week_start + timedelta(days=6)
    seen: set[tuple[date, int]] = set()
    for item in items:
        if not (week.week_start <= item.work_date <= week_end):
            raise AppError(422, "WORK_DATE_OUTSIDE_WEEK", "需求日期不在排班周内")
        key = (item.work_date, item.shift_template_id)
        if key in seen:
            raise AppError(422, "DUPLICATE_REQUIREMENT_SLOT", "需求时段重复")
        seen.add(key)

    shift_ids = {item.shift_template_id for item in items}
    shifts = {
        shift.id: shift
        for shift in session.scalars(
            select(ShiftTemplate).where(
                ShiftTemplate.store_id == week.store_id,
                ShiftTemplate.id.in_(shift_ids),
            )
        )
    } if shift_ids else {}
    if len(shifts) != len(shift_ids):
        raise AppError(404, "SHIFT_NOT_FOUND", "班次模板不存在")

    existing_shift_ids = set(
        session.scalars(
            select(ShiftRequirement.shift_template_id).where(
                ShiftRequirement.week_id == week.id
            )
        )
    )
    for item in items:
        if (
            item.required_count > 0
            and not shifts[item.shift_template_id].is_active
            and item.shift_template_id not in existing_shift_ids
        ):
            raise AppError(422, "SHIFT_INACTIVE", "停用班次不能加入新需求")

    session.query(ShiftRequirement).filter(
        ShiftRequirement.week_id == week.id
    ).delete(synchronize_session=False)
    for item in items:
        session.add(
            ShiftRequirement(
                week_id=week.id,
                work_date=item.work_date,
                shift_template_id=item.shift_template_id,
                required_count=item.required_count,
            )
        )
    week.draft_updated_at = _utcnow_naive()
    session.commit()


def list_week_summaries(session: Session, store_id: int) -> list[WeekSummary]:
    has_draft = exists(
        select(DraftAssignment.id).where(
            DraftAssignment.week_id == ScheduleWeek.id
        )
    )
    rows = session.execute(
        select(ScheduleWeek, has_draft.label("has_draft"))
        .where(ScheduleWeek.store_id == store_id)
        .order_by(ScheduleWeek.week_start.desc())
    ).all()
    return [
        WeekSummary(
            id=week.id,
            week_start=week.week_start,
            collection_status=week.collection_status,
            has_draft=bool(draft_flag),
            published_version=week.published_version,
            published_at=week.published_at,
            draft_updated_at=week.draft_updated_at,
        )
        for week, draft_flag in rows
    ]


def get_week_workspace(session: Session, week_id: int) -> WeekWorkspaceOut:
    week = session.get(ScheduleWeek, week_id)
    if week is None:
        raise AppError(404, "WEEK_NOT_FOUND", "排班周不存在")
    store = session.get(Store, week.store_id)
    assert store is not None

    requirement_rows = session.execute(
        select(ShiftRequirement, ShiftTemplate.sort_order)
        .join(
            ShiftTemplate,
            ShiftTemplate.id == ShiftRequirement.shift_template_id,
        )
        .where(ShiftRequirement.week_id == week.id)
        .order_by(
            ShiftRequirement.work_date,
            ShiftTemplate.sort_order,
            ShiftRequirement.shift_template_id,
        )
    ).all()
    requirements = [
        RequirementOut(
            work_date=requirement.work_date,
            shift_template_id=requirement.shift_template_id,
            required_count=requirement.required_count,
        )
        for requirement, _ in requirement_rows
    ]

    draft_rows = session.execute(
        select(DraftAssignment, ShiftTemplate.sort_order)
        .join(
            ShiftTemplate,
            ShiftTemplate.id == DraftAssignment.shift_template_id,
        )
        .where(DraftAssignment.week_id == week.id)
        .order_by(
            DraftAssignment.work_date,
            ShiftTemplate.sort_order,
            DraftAssignment.shift_template_id,
            DraftAssignment.employee_id,
        )
    ).all()
    drafts = [
        DraftAssignmentOut(
            id=assignment.id,
            work_date=assignment.work_date,
            shift_template_id=assignment.shift_template_id,
            employee_id=assignment.employee_id,
        )
        for assignment, _ in draft_rows
    ]

    referenced_employee_ids = {assignment.employee_id for assignment, _ in draft_rows}
    employee_query = select(Employee).where(Employee.store_id == week.store_id)
    if referenced_employee_ids:
        employee_query = employee_query.where(
            Employee.is_active.is_(True)
            | Employee.id.in_(referenced_employee_ids)
        )
    else:
        employee_query = employee_query.where(Employee.is_active.is_(True))
    employees = list(session.scalars(employee_query.order_by(Employee.id)))

    requirement_shift_ids = {item.shift_template_id for item in requirements}
    draft_shift_ids = {item.shift_template_id for item in drafts}
    referenced_shift_ids = requirement_shift_ids | draft_shift_ids
    shift_query = select(ShiftTemplate).where(
        ShiftTemplate.store_id == week.store_id
    )
    if referenced_shift_ids:
        shift_query = shift_query.where(
            ShiftTemplate.is_active.is_(True)
            | ShiftTemplate.id.in_(referenced_shift_ids)
        )
    else:
        shift_query = shift_query.where(ShiftTemplate.is_active.is_(True))
    shifts = list(
        session.scalars(
            shift_query.order_by(ShiftTemplate.sort_order, ShiftTemplate.id)
        )
    )

    active_employees = list(
        session.scalars(
            select(Employee)
            .where(
                Employee.store_id == week.store_id,
                Employee.is_active.is_(True),
            )
            .order_by(Employee.id)
        )
    )
    responses = {
        response.employee_id: response
        for response in session.scalars(
            select(AvailabilityResponse).where(
                AvailabilityResponse.week_id == week.id
            )
        )
    }
    availability = [
        AvailabilityStatusOut(
            employee_id=employee.id,
            display_name=employee.display_name,
            submitted=employee.id in responses,
            submitted_at=(
                responses[employee.id].submitted_at
                if employee.id in responses
                else None
            ),
        )
        for employee in active_employees
    ]

    validation = None
    from app.services.scheduling import get_validation_out

    validation = get_validation_out(session, week)

    workspace = WeekWorkspaceOut(
        store=StoreOut(id=store.id, name=store.name),
        week=week_to_out(week),
        employees=[_employee_out(employee) for employee in employees],
        shift_templates=[_shift_out(shift) for shift in shifts],
        requirements=requirements,
        availability=availability,
        draft_assignments=drafts,
        validation=validation,
    )
    from app.services.publishing import compute_draft_signature, get_latest_snapshot

    latest_snapshot = get_latest_snapshot(session, week.id)
    if latest_snapshot is not None:
        workspace.week.is_dirty = (
            compute_draft_signature(workspace)
            != latest_snapshot.signature_hash
        )
    return workspace
