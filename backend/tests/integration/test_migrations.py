from datetime import date, time

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.models import (
    DraftAssignment,
    Employee,
    ScheduleWeek,
    ShiftRequirement,
    ShiftTemplate,
    Store,
)


def test_upgrade_head_creates_all_tables(migrated_engine):
    tables = set(inspect(migrated_engine).get_table_names())
    assert {
        "pilot_invites",
        "stores",
        "managers",
        "manager_sessions",
        "employees",
        "shift_templates",
        "schedule_weeks",
        "shift_requirements",
        "availability_responses",
        "draft_assignments",
        "published_snapshots",
    } <= tables


def test_week_and_assignment_uniqueness(db_session):
    store = Store(name="转角奶茶")
    db_session.add(store)
    db_session.flush()

    week = ScheduleWeek(
        store_id=store.id,
        week_start=date(2026, 12, 21),
        collection_status="open",
        availability_token="a" * 43,
        schedule_token="s" * 43,
    )
    db_session.add(week)
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                ScheduleWeek(
                    store_id=store.id,
                    week_start=date(2026, 12, 21),
                    collection_status="open",
                    availability_token="b" * 43,
                    schedule_token="t" * 43,
                )
            )
            db_session.flush()

    employee = Employee(
        store_id=store.id,
        display_name="小王",
        display_name_key="小王",
        personal_code_hash="hash-code",
        max_weekly_minutes=2400,
    )
    shift = ShiftTemplate(
        store_id=store.id,
        name="早班",
        start_time=time(8),
        end_time=time(16),
        crosses_midnight=False,
        sort_order=1,
    )
    db_session.add_all([employee, shift])
    db_session.flush()

    requirement = ShiftRequirement(
        week_id=week.id,
        work_date=date(2026, 12, 21),
        shift_template_id=shift.id,
        required_count=2,
    )
    assignment = DraftAssignment(
        week_id=week.id,
        work_date=date(2026, 12, 21),
        shift_template_id=shift.id,
        employee_id=employee.id,
    )
    db_session.add_all([requirement, assignment])
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                DraftAssignment(
                    week_id=week.id,
                    work_date=date(2026, 12, 21),
                    shift_template_id=shift.id,
                    employee_id=employee.id,
                )
            )
            db_session.flush()
