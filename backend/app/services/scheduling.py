from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.domain.planner import generate_assignments
from app.domain.time_rules import ShiftSpec
from app.domain.validation import (
    AvailabilitySnapshot,
    DraftAssignmentSpec,
    EmployeeSpec,
    Issue,
    RequirementSpec,
    validate_schedule,
)
from app.models import (
    AvailabilityResponse,
    DraftAssignment,
    Employee,
    ScheduleWeek,
    ShiftRequirement,
    ShiftTemplate,
)
from app.schemas.schedule import IssueOut, StaffCountOut, ValidationOut
from app.schemas.weeks import WeekWorkspaceOut
from app.services.weeks import get_week_workspace


@dataclass
class ScheduleContext:
    week: ScheduleWeek
    shifts: dict[int, ShiftSpec]
    employees: dict[int, EmployeeSpec]
    requirements: list[RequirementSpec]
    availability: dict[int, AvailabilitySnapshot]
    drafts: list[DraftAssignment]


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def _parse_availability(
    response: AvailabilityResponse | None,
) -> AvailabilitySnapshot:
    if response is None:
        return AvailabilitySnapshot(submitted=False)
    available: dict[tuple[date, int], bool] = {}
    for item in response.slots_json or []:
        try:
            key = (date.fromisoformat(item["date"]), int(item["shift_template_id"]))
        except (KeyError, TypeError, ValueError):
            continue
        available[key] = bool(item.get("available", False))
    return AvailabilitySnapshot(submitted=True, available=available)


def _load_context(
    session: Session,
    week_id: int,
    *,
    locked_week: ScheduleWeek | None = None,
) -> ScheduleContext:
    week = locked_week
    if week is None:
        week = session.get(ScheduleWeek, week_id)
    if week is None:
        raise AppError(404, "WEEK_NOT_FOUND", "排班周不存在")

    shift_models = list(
        session.scalars(
            select(ShiftTemplate)
            .where(ShiftTemplate.store_id == week.store_id)
            .order_by(ShiftTemplate.sort_order, ShiftTemplate.id)
        )
    )
    employee_models = list(
        session.scalars(
            select(Employee)
            .where(Employee.store_id == week.store_id)
            .order_by(Employee.id)
        )
    )
    requirements = [
        RequirementSpec(
            work_date=item.work_date,
            shift_template_id=item.shift_template_id,
            required_count=item.required_count,
        )
        for item in session.scalars(
            select(ShiftRequirement).where(ShiftRequirement.week_id == week.id)
        )
    ]
    responses = {
        response.employee_id: response
        for response in session.scalars(
            select(AvailabilityResponse).where(
                AvailabilityResponse.week_id == week.id
            )
        )
    }
    drafts = list(
        session.scalars(
            select(DraftAssignment).where(DraftAssignment.week_id == week.id)
        )
    )

    return ScheduleContext(
        week=week,
        shifts={
            shift.id: ShiftSpec(
                id=shift.id,
                name=shift.name,
                start_time=shift.start_time,
                end_time=shift.end_time,
                crosses_midnight=shift.crosses_midnight,
                is_active=shift.is_active,
                sort_order=shift.sort_order,
            )
            for shift in shift_models
        },
        employees={
            employee.id: EmployeeSpec(
                id=employee.id,
                display_name=employee.display_name,
                is_active=employee.is_active,
                max_weekly_minutes=employee.max_weekly_minutes,
            )
            for employee in employee_models
        },
        requirements=requirements,
        availability={
            employee.id: _parse_availability(responses.get(employee.id))
            for employee in employee_models
        },
        drafts=drafts,
    )


def _issue_out(issue: Issue) -> IssueOut:
    return IssueOut(
        code=issue.code,
        message=issue.message,
        work_date=issue.work_date,
        shift_template_id=issue.shift_template_id,
        employee_id=issue.employee_id,
    )


def _validation_out(context: ScheduleContext) -> ValidationOut:
    assignments = [
        DraftAssignmentSpec(
            id=item.id,
            work_date=item.work_date,
            shift_template_id=item.shift_template_id,
            employee_id=item.employee_id,
        )
        for item in context.drafts
    ]
    result = validate_schedule(
        week_start=context.week.week_start,
        requirements=context.requirements,
        shifts=context.shifts,
        employees=context.employees,
        assignments=assignments,
        availability=context.availability,
    )
    ordered_staff_counts = sorted(
        result.staff_counts.items(),
        key=lambda pair: (
            pair[0][0],
            context.shifts[pair[0][1]].sort_order
            if pair[0][1] in context.shifts
            else 10**9,
            pair[0][1],
        ),
    )
    return ValidationOut(
        blocking_errors=[_issue_out(issue) for issue in result.blocking_errors],
        warnings=[_issue_out(issue) for issue in result.warnings],
        employee_minutes=dict(result.employee_minutes),
        staff_counts=[
            StaffCountOut(
                work_date=slot[0],
                shift_template_id=slot[1],
                assigned_count=count,
            )
            for slot, count in ordered_staff_counts
        ],
    )


def get_validation_out(
    session: Session, week: ScheduleWeek
) -> ValidationOut:
    return _validation_out(_load_context(session, week.id, locked_week=week))


def _locked_week(session: Session, week_id: int) -> ScheduleWeek:
    week = session.scalar(
        select(ScheduleWeek)
        .where(ScheduleWeek.id == week_id)
        .with_for_update()
    )
    if week is None:
        raise AppError(404, "WEEK_NOT_FOUND", "排班周不存在")
    return week


def generate_week_draft(
    session: Session,
    week_id: int,
    mode: str,
) -> WeekWorkspaceOut:
    if mode not in {"replace", "fill_gaps"}:
        raise AppError(422, "INVALID_GENERATE_MODE", "生成模式无效")
    week = _locked_week(session, week_id)
    context = _load_context(session, week_id, locked_week=week)
    existing = [
        DraftAssignmentSpec(
            id=item.id,
            work_date=item.work_date,
            shift_template_id=item.shift_template_id,
            employee_id=item.employee_id,
        )
        for item in context.drafts
    ]
    result = generate_assignments(
        week_start=week.week_start,
        requirements=context.requirements,
        shifts=context.shifts,
        employees=context.employees,
        availability=context.availability,
        existing_assignments=existing,
        mode=mode,
    )

    if mode == "replace":
        session.query(DraftAssignment).filter(
            DraftAssignment.week_id == week.id
        ).delete(synchronize_session=False)
        existing_keys: set[tuple[date, int, int]] = set()
    else:
        existing_keys = {
            (item.work_date, item.shift_template_id, item.employee_id)
            for item in context.drafts
        }

    for proposed in result.assignments:
        key = (
            proposed.work_date,
            proposed.shift_template_id,
            proposed.employee_id,
        )
        if key in existing_keys:
            continue
        session.add(
            DraftAssignment(
                week_id=week.id,
                work_date=proposed.work_date,
                shift_template_id=proposed.shift_template_id,
                employee_id=proposed.employee_id,
            )
        )
    week.draft_updated_at = _utcnow_naive()
    session.commit()
    return get_week_workspace(session, week_id)


def add_assignment(
    session: Session,
    week_id: int,
    work_date: date,
    shift_template_id: int,
    employee_id: int,
) -> WeekWorkspaceOut:
    week = _locked_week(session, week_id)
    week_end = week.week_start + timedelta(days=6)
    if not (week.week_start <= work_date <= week_end):
        raise AppError(422, "WORK_DATE_OUTSIDE_WEEK", "分配日期不在排班周内")
    context = _load_context(session, week_id, locked_week=week)
    if shift_template_id not in context.shifts:
        raise AppError(404, "SHIFT_NOT_FOUND", "班次模板不存在")
    if employee_id not in context.employees:
        raise AppError(404, "EMPLOYEE_NOT_FOUND", "员工不存在")
    if any(
        item.work_date == work_date
        and item.shift_template_id == shift_template_id
        and item.employee_id == employee_id
        for item in context.drafts
    ):
        raise AppError(409, "DUPLICATE_ASSIGNMENT", "同一员工在同一班次被重复安排")

    proposed_assignments = [
        DraftAssignmentSpec(
            id=item.id,
            work_date=item.work_date,
            shift_template_id=item.shift_template_id,
            employee_id=item.employee_id,
        )
        for item in context.drafts
    ]
    proposed_assignments.append(
        DraftAssignmentSpec(
            id=None,
            work_date=work_date,
            shift_template_id=shift_template_id,
            employee_id=employee_id,
        )
    )
    validation = validate_schedule(
        week_start=week.week_start,
        requirements=context.requirements,
        shifts=context.shifts,
        employees=context.employees,
        assignments=proposed_assignments,
        availability=context.availability,
    )
    if validation.blocking_errors:
        first = validation.blocking_errors[0]
        raise AppError(409, first.code, first.message)

    session.add(
        DraftAssignment(
            week_id=week.id,
            work_date=work_date,
            shift_template_id=shift_template_id,
            employee_id=employee_id,
        )
    )
    week.draft_updated_at = _utcnow_naive()
    session.commit()
    return get_week_workspace(session, week_id)


def remove_assignment(
    session: Session,
    week_id: int,
    assignment_id: int,
) -> WeekWorkspaceOut:
    week = _locked_week(session, week_id)
    assignment = session.scalar(
        select(DraftAssignment).where(
            DraftAssignment.id == assignment_id,
            DraftAssignment.week_id == week.id,
        )
    )
    if assignment is None:
        raise AppError(404, "ASSIGNMENT_NOT_FOUND", "草稿分配不存在")
    session.delete(assignment)
    week.draft_updated_at = _utcnow_naive()
    session.commit()
    return get_week_workspace(session, week_id)
