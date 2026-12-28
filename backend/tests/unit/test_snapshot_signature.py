from datetime import date, datetime, time, timezone

from app.domain.time_rules import ShiftSpec
from app.domain.validation import AvailabilitySnapshot, DraftAssignmentSpec, EmployeeSpec, RequirementSpec, validate_schedule
from app.schemas.auth import StoreOut
from app.schemas.schedule import StaffCountOut, ValidationOut
from app.schemas.shift_templates import ShiftTemplateOut
from app.schemas.weeks import (
    DraftAssignmentOut,
    RequirementOut,
    WeekOut,
    WeekWorkspaceOut,
    WorkspaceEmployeeOut,
)
from app.services.publishing import build_published_snapshot, compute_draft_signature


def workspace_factory(
    *,
    employee_name="小王",
    shift_end=time(16),
    required_count=2,
    version=0,
    published_at=None,
):
    week_start = date(2026, 12, 21)
    shift = ShiftSpec(
        id=1,
        name="早班",
        start_time=time(8),
        end_time=shift_end,
        crosses_midnight=False,
        is_active=True,
        sort_order=1,
    )
    employee = EmployeeSpec(id=2, display_name=employee_name, is_active=True)
    requirement = RequirementSpec(week_start, 1, required_count)
    assignment = DraftAssignmentSpec(
        id=3,
        work_date=week_start,
        shift_template_id=1,
        employee_id=2,
    )
    validation = validate_schedule(
        week_start=week_start,
        requirements=[requirement],
        shifts=[shift],
        employees=[employee],
        assignments=[assignment],
        availability={
            2: AvailabilitySnapshot(
                submitted=True,
                available={(week_start, 1): True},
            )
        },
    )
    return WeekWorkspaceOut(
        store=StoreOut(id=1, name="转角奶茶"),
        week=WeekOut(
            id=1,
            week_start=week_start,
            collection_status="open",
            availability_path=None,
            schedule_path="/s/token-a" if version else None,
            published_version=version,
            published_at=published_at,
            draft_updated_at=None,
            is_dirty=False,
        ),
        employees=[
            WorkspaceEmployeeOut(
                id=2,
                display_name=employee_name,
                is_active=True,
                max_weekly_hours=None,
            )
        ],
        shift_templates=[
            ShiftTemplateOut(
                id=1,
                name="早班",
                start_time=time(8),
                end_time=shift_end,
                crosses_midnight=False,
                is_active=True,
                sort_order=1,
                duration_minutes=validation.employee_minutes[2],
            )
        ],
        requirements=[
            RequirementOut(
                work_date=week_start,
                shift_template_id=1,
                required_count=required_count,
            )
        ],
        availability=[],
        draft_assignments=[
            DraftAssignmentOut(
                id=3,
                work_date=week_start,
                shift_template_id=1,
                employee_id=2,
            )
        ],
        validation=ValidationOut(
            blocking_errors=[],
            warnings=[],
            employee_minutes=dict(validation.employee_minutes),
            staff_counts=[
                StaffCountOut(
                    work_date=slot[0],
                    shift_template_id=slot[1],
                    assigned_count=count,
                )
                for slot, count in validation.staff_counts.items()
            ],
        ),
    )


def test_signature_excludes_version_time_and_requirement_count():
    base = workspace_factory()
    same = workspace_factory(
        version=9,
        published_at=datetime(2026, 12, 22, 1, 2, 3, tzinfo=timezone.utc),
        required_count=5,
    )
    assert compute_draft_signature(base) == compute_draft_signature(same)


def test_signature_changes_for_employee_name_shift_definition_or_assignment():
    base = workspace_factory()
    assert compute_draft_signature(base) != compute_draft_signature(
        workspace_factory(employee_name="小王 B")
    )
    assert compute_draft_signature(base) != compute_draft_signature(
        workspace_factory(shift_end=time(17))
    )
    changed = workspace_factory()
    changed.draft_assignments[0].employee_id = 99
    assert compute_draft_signature(base) != compute_draft_signature(changed)


def test_published_snapshot_contains_required_shift_and_frozen_names():
    published_at = datetime(
        2026, 12, 21, 10, 30, 0, tzinfo=timezone.utc
    )
    snapshot = build_published_snapshot(
        workspace_factory(), version=2, published_at=published_at
    )

    assert snapshot["version"] == 2
    assert snapshot["store_name"] == "转角奶茶"
    assert snapshot["published_at"].endswith("+08:00")
    monday = snapshot["days"][0]
    assert monday["date"] == "2026-12-21"
    shift = monday["shifts"][0]
    assert shift["required_count"] == 2
    assert shift["employees"] == [{"employee_id": 2, "display_name": "小王"}]
    assert snapshot["employees"][0]["total_minutes"] == 480
    assert snapshot["employees"][0]["assignments"] == [
        {"date": "2026-12-21", "shift_template_id": 1}
    ]
