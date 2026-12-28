import hashlib
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import generate_token
from app.domain.shifts import validate_shift_definition
from app.models import PublishedSnapshot, ScheduleWeek
from app.schemas.weeks import WeekWorkspaceOut
from app.services.weeks import get_week_workspace

SHANGHAI_TZ = timezone(timedelta(hours=8))


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def _now_shanghai() -> datetime:
    return datetime.now(SHANGHAI_TZ).replace(microsecond=0)


def _time_text(value) -> str:
    return value.strftime("%H:%M")


def _published_at_text(value: datetime) -> str:
    if value.tzinfo is None:
        aware = value.replace(tzinfo=SHANGHAI_TZ)
    else:
        aware = value.astimezone(SHANGHAI_TZ)
    return aware.isoformat(timespec="seconds")


def _employee_minutes(workspace: WeekWorkspaceOut) -> dict[int, int]:
    if workspace.validation is not None:
        return dict(workspace.validation.employee_minutes)
    shifts = {shift.id: shift for shift in workspace.shift_templates}
    minutes = {employee.id: 0 for employee in workspace.employees}
    for assignment in workspace.draft_assignments:
        shift = shifts.get(assignment.shift_template_id)
        if shift is not None and assignment.employee_id in minutes:
            minutes[assignment.employee_id] += validate_shift_definition(
                shift.start_time, shift.end_time, shift.crosses_midnight
            )
    return minutes


def _snapshot_parts(
    workspace: WeekWorkspaceOut,
    *,
    include_required_count: bool,
) -> tuple[list[dict], list[dict]]:
    shifts = {shift.id: shift for shift in workspace.shift_templates}
    employees = {employee.id: employee for employee in workspace.employees}
    requirements = {
        (item.work_date, item.shift_template_id): item.required_count
        for item in workspace.requirements
    }
    assignments_by_slot: dict[tuple, list] = {}
    assignments_by_employee: dict[int, list] = {}
    for assignment in workspace.draft_assignments:
        assignments_by_slot.setdefault(
            (assignment.work_date, assignment.shift_template_id), []
        ).append(assignment)
        assignments_by_employee.setdefault(assignment.employee_id, []).append(
            assignment
        )

    days: list[dict] = []
    for offset in range(7):
        work_date = workspace.week.week_start + timedelta(days=offset)
        shift_ids = {
            shift_id
            for (req_date, shift_id) in requirements
            if req_date == work_date
        } | {
            shift_id
            for (assignment_date, shift_id) in assignments_by_slot
            if assignment_date == work_date
        }
        ordered_shift_ids = sorted(
            shift_ids,
            key=lambda shift_id: (
                shifts[shift_id].sort_order
                if shift_id in shifts
                else 10**9,
                shift_id,
            ),
        )
        day_shifts = []
        for shift_id in ordered_shift_ids:
            shift = shifts.get(shift_id)
            if shift is None:
                continue
            slot_assignments = sorted(
                assignments_by_slot.get((work_date, shift_id), ()),
                key=lambda item: item.employee_id,
            )
            item = {
                "shift_template_id": shift.id,
                "name": shift.name,
                "start_time": _time_text(shift.start_time),
                "end_time": _time_text(shift.end_time),
                "crosses_midnight": shift.crosses_midnight,
                "employees": [
                    {
                        "employee_id": assignment.employee_id,
                        "display_name": (
                            employees[assignment.employee_id].display_name
                            if assignment.employee_id in employees
                            else f"#{assignment.employee_id}"
                        ),
                    }
                    for assignment in slot_assignments
                ],
            }
            if include_required_count:
                item["required_count"] = requirements.get((work_date, shift_id), 0)
            day_shifts.append(item)
        days.append({"date": work_date.isoformat(), "shifts": day_shifts})

    minutes = _employee_minutes(workspace)
    employee_items = []
    for employee in sorted(workspace.employees, key=lambda item: item.id):
        employee_assignments = sorted(
            assignments_by_employee.get(employee.id, ()),
            key=lambda item: (
                item.work_date,
                shifts[item.shift_template_id].sort_order
                if item.shift_template_id in shifts
                else 10**9,
                item.shift_template_id,
            ),
        )
        employee_items.append(
            {
                "employee_id": employee.id,
                "display_name": employee.display_name,
                "total_minutes": minutes.get(employee.id, 0),
                "assignments": [
                    {
                        "date": assignment.work_date.isoformat(),
                        "shift_template_id": assignment.shift_template_id,
                    }
                    for assignment in employee_assignments
                ],
            }
        )
    return days, employee_items


def compute_draft_signature(workspace: WeekWorkspaceOut) -> str:
    days, employees = _snapshot_parts(
        workspace, include_required_count=False
    )
    payload = {
        "store_name": workspace.store.name,
        "week_start": workspace.week.week_start.isoformat(),
        "days": days,
        "employees": employees,
    }
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def build_published_snapshot(
    workspace: WeekWorkspaceOut,
    version: int,
    published_at: datetime,
) -> dict:
    days, employees = _snapshot_parts(
        workspace, include_required_count=True
    )
    return {
        "store_name": workspace.store.name,
        "week_start": workspace.week.week_start.isoformat(),
        "version": version,
        "published_at": _published_at_text(published_at),
        "days": days,
        "employees": employees,
    }


def get_latest_snapshot(
    session: Session, week_id: int
) -> PublishedSnapshot | None:
    return session.scalar(
        select(PublishedSnapshot)
        .where(PublishedSnapshot.week_id == week_id)
        .order_by(PublishedSnapshot.version.desc())
        .limit(1)
    )


def publish_week(
    session: Session,
    week_id: int,
    acknowledge_warnings: bool,
) -> WeekWorkspaceOut:
    week = session.scalar(
        select(ScheduleWeek)
        .where(ScheduleWeek.id == week_id)
        .with_for_update()
    )
    if week is None:
        raise AppError(404, "WEEK_NOT_FOUND", "排班周不存在")
    workspace = get_week_workspace(session, week_id)
    validation = workspace.validation
    if validation is not None and validation.blocking_errors:
        raise AppError(409, "BLOCKING_ERRORS", "存在阻断错误，不能发布")
    if (
        validation is not None
        and validation.warnings
        and not acknowledge_warnings
    ):
        raise AppError(
            409,
            "WARNINGS_NOT_ACKNOWLEDGED",
            "请确认警告后再发布",
        )

    version = week.published_version + 1
    now_aware = _now_shanghai()
    now_naive = now_aware.replace(tzinfo=None)
    snapshot_json = build_published_snapshot(
        workspace, version=version, published_at=now_aware
    )
    signature = compute_draft_signature(workspace)
    session.add(
        PublishedSnapshot(
            week_id=week.id,
            version=version,
            snapshot_json=snapshot_json,
            signature_hash=signature,
            published_at=now_naive,
        )
    )
    week.published_version = version
    week.published_at = now_naive
    if not week.schedule_token:
        week.schedule_token = generate_token()
    week.updated_at = _utcnow_naive()
    session.commit()
    return get_week_workspace(session, week_id)


def reset_schedule_token(
    session: Session, week_id: int
) -> WeekWorkspaceOut:
    week = session.scalar(
        select(ScheduleWeek)
        .where(ScheduleWeek.id == week_id)
        .with_for_update()
    )
    if week is None:
        raise AppError(404, "WEEK_NOT_FOUND", "排班周不存在")
    week.schedule_token = generate_token()
    week.updated_at = _utcnow_naive()
    session.commit()
    return get_week_workspace(session, week_id)
