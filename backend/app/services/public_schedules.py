from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import PublishedSnapshot, ScheduleWeek
from app.schemas.public_schedule import (
    PublicScheduleAssignmentOut,
    PublicScheduleDayOut,
    PublicScheduleEmployeeOut,
    PublicScheduleEmployeeRef,
    PublicScheduleOut,
    PublicScheduleShiftOut,
)
from app.services.schedule_image import render_schedule_png


def _snapshot_for_token(
    session: Session, token: str
) -> tuple[ScheduleWeek, PublishedSnapshot]:
    week = session.scalar(
        select(ScheduleWeek).where(
            ScheduleWeek.schedule_token == token,
            ScheduleWeek.published_version > 0,
        )
    )
    if week is None:
        raise AppError(404, "PUBLIC_SCHEDULE_NOT_FOUND", "链接无效或班表尚未发布")
    snapshot = session.scalar(
        select(PublishedSnapshot).where(
            PublishedSnapshot.week_id == week.id,
            PublishedSnapshot.version == week.published_version,
        )
    )
    if snapshot is None:
        raise AppError(404, "PUBLIC_SCHEDULE_NOT_FOUND", "链接无效或班表尚未发布")
    return week, snapshot


def get_public_schedule(session: Session, token: str) -> PublicScheduleOut:
    _, snapshot_row = _snapshot_for_token(session, token)
    snapshot = snapshot_row.snapshot_json

    shift_definitions: dict[int, dict] = {}
    days: list[PublicScheduleDayOut] = []
    for day in snapshot.get("days", []):
        shifts: list[PublicScheduleShiftOut] = []
        for shift in day.get("shifts", []):
            shift_id = int(shift["shift_template_id"])
            definition = {
                "shift_template_id": shift_id,
                "name": shift["name"],
                "start_time": shift["start_time"],
                "end_time": shift["end_time"],
                "crosses_midnight": bool(shift["crosses_midnight"]),
            }
            shift_definitions[shift_id] = definition
            employees = [
                PublicScheduleEmployeeRef(
                    employee_id=int(employee["employee_id"]),
                    display_name=employee["display_name"],
                )
                for employee in shift.get("employees", [])
            ]
            shifts.append(
                PublicScheduleShiftOut(**definition, employees=employees)
            )
        days.append(
            PublicScheduleDayOut(date=day["date"], shifts=shifts)
        )

    employees: list[PublicScheduleEmployeeOut] = []
    for employee in snapshot.get("employees", []):
        assignments = []
        for assignment in employee.get("assignments", []):
            shift_id = int(assignment["shift_template_id"])
            definition = shift_definitions.get(
                shift_id,
                {
                    "name": "",
                    "start_time": "",
                    "end_time": "",
                    "crosses_midnight": False,
                },
            )
            assignments.append(
                PublicScheduleAssignmentOut(
                    date=assignment["date"],
                    shift_template_id=shift_id,
                    shift_name=definition["name"],
                    start_time=definition["start_time"],
                    end_time=definition["end_time"],
                    crosses_midnight=bool(definition["crosses_midnight"]),
                )
            )
        employees.append(
            PublicScheduleEmployeeOut(
                employee_id=int(employee["employee_id"]),
                display_name=employee["display_name"],
                total_minutes=int(employee.get("total_minutes", 0)),
                assignments=assignments,
            )
        )

    return PublicScheduleOut(
        store_name=snapshot["store_name"],
        week_start=snapshot["week_start"],
        version=int(snapshot["version"]),
        published_at=snapshot["published_at"],
        days=days,
        employees=employees,
    )


def get_public_schedule_image(session: Session, token: str) -> bytes:
    _, snapshot = _snapshot_for_token(session, token)
    return render_schedule_png(snapshot.snapshot_json)


def get_schedule_image_for_week(session: Session, week_id: int) -> bytes:
    week = session.get(ScheduleWeek, week_id)
    if week is None or week.published_version == 0:
        raise AppError(404, "PUBLIC_SCHEDULE_NOT_FOUND", "班表尚未发布")
    snapshot = session.scalar(
        select(PublishedSnapshot).where(
            PublishedSnapshot.week_id == week.id,
            PublishedSnapshot.version == week.published_version,
        )
    )
    if snapshot is None:
        raise AppError(404, "PUBLIC_SCHEDULE_NOT_FOUND", "班表尚未发布")
    return render_schedule_png(snapshot.snapshot_json)
