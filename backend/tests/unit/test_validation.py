from datetime import date, time

from app.domain.time_rules import ShiftSpec
from app.domain.validation import (
    AvailabilitySnapshot,
    DraftAssignmentSpec,
    EmployeeSpec,
    RequirementSpec,
    validate_schedule,
)

MONDAY = date(2026, 12, 21)
TUESDAY = date(2026, 12, 22)


def shift(shift_id, start, end, crosses=False, active=True):
    return ShiftSpec(
        id=shift_id,
        name=f"班次{shift_id}",
        start_time=start,
        end_time=end,
        crosses_midnight=crosses,
        is_active=active,
        sort_order=shift_id,
    )


def codes(issues):
    return {issue.code for issue in issues}


def test_validation_emits_exact_warning_codes_and_blocks_overlap():
    shifts = {
        1: shift(1, time(22), time(2), crosses=True),
        2: shift(2, time(0), time(8)),
        3: shift(3, time(8), time(16)),
        4: shift(4, time(16), time(20), active=False),
    }
    employees = {
        1: EmployeeSpec(id=1, display_name="甲", max_weekly_minutes=600),
        2: EmployeeSpec(id=2, display_name="乙"),
    }
    requirements = [
        RequirementSpec(MONDAY, 1, 1),
        RequirementSpec(TUESDAY, 2, 1),
        RequirementSpec(TUESDAY, 3, 2),
        RequirementSpec(TUESDAY, 4, 1),
    ]
    assignments = [
        DraftAssignmentSpec(
            id=1, work_date=MONDAY, shift_template_id=1, employee_id=1
        ),
        DraftAssignmentSpec(
            id=2, work_date=TUESDAY, shift_template_id=2, employee_id=1
        ),
        DraftAssignmentSpec(
            id=3, work_date=TUESDAY, shift_template_id=3, employee_id=2
        ),
        DraftAssignmentSpec(
            id=4, work_date=TUESDAY, shift_template_id=4, employee_id=2
        ),
    ]
    availability = {
        1: AvailabilitySnapshot(
            submitted=True,
            available={(MONDAY, 1): True, (TUESDAY, 2): True},
        ),
        2: AvailabilitySnapshot(submitted=False),
    }

    result = validate_schedule(
        week_start=MONDAY,
        requirements=requirements,
        shifts=shifts,
        employees=employees,
        assignments=assignments,
        availability=availability,
    )

    assert "OVERLAPPING_ASSIGNMENT" in codes(result.blocking_errors)
    assert {
        "SHIFT_INACTIVE",
        "UNAVAILABLE_OR_UNSUBMITTED",
        "OVER_WEEKLY_HOURS",
        "UNDERSTAFFED",
    } <= codes(result.warnings)
    assert result.employee_minutes == {1: 720, 2: 720}
    assert result.staff_counts[(TUESDAY, 3)] == 1


def test_duplicate_assignment_is_blocking():
    shifts = {1: shift(1, time(8), time(16))}
    employees = {1: EmployeeSpec(id=1, display_name="甲")}
    requirements = [RequirementSpec(MONDAY, 1, 1)]
    assignment = DraftAssignmentSpec(
        id=1, work_date=MONDAY, shift_template_id=1, employee_id=1
    )
    result = validate_schedule(
        week_start=MONDAY,
        requirements=requirements,
        shifts=shifts,
        employees=employees,
        assignments=[assignment, assignment],
        availability={
            1: AvailabilitySnapshot(
                submitted=True, available={(MONDAY, 1): True}
            )
        },
    )
    assert "DUPLICATE_ASSIGNMENT" in codes(result.blocking_errors)


def test_inactive_employee_and_overstaffed_are_warnings():
    shifts = {1: shift(1, time(8), time(16))}
    employees = {
        1: EmployeeSpec(id=1, display_name="离职员工", is_active=False)
    }
    requirements = [RequirementSpec(MONDAY, 1, 0)]
    assignments = [
        DraftAssignmentSpec(
            id=1, work_date=MONDAY, shift_template_id=1, employee_id=1
        )
    ]
    result = validate_schedule(
        week_start=MONDAY,
        requirements=requirements,
        shifts=shifts,
        employees=employees,
        assignments=assignments,
        availability={
            1: AvailabilitySnapshot(
                submitted=True, available={(MONDAY, 1): True}
            )
        },
    )
    assert {"EMPLOYEE_INACTIVE", "OVERSTAFFED"} <= codes(result.warnings)
    assert result.blocking_errors == ()


def test_inactive_shift_requirement_warns_even_with_zero_assignments():
    shifts = {1: shift(1, time(8), time(16), active=False)}
    employees = {1: EmployeeSpec(id=1, display_name="甲")}
    requirements = [RequirementSpec(MONDAY, 1, 1)]
    result = validate_schedule(
        week_start=MONDAY,
        requirements=requirements,
        shifts=shifts,
        employees=employees,
        assignments=[],
        availability={},
    )
    assert {"SHIFT_INACTIVE", "UNDERSTAFFED"} <= codes(result.warnings)


def test_issues_are_sorted_by_slot_employee_and_code():
    shifts = {
        1: shift(1, time(8), time(16)),
        2: shift(2, time(16), time(22)),
    }
    employees = {
        2: EmployeeSpec(id=2, display_name="乙"),
        1: EmployeeSpec(id=1, display_name="甲"),
    }
    requirements = [
        RequirementSpec(TUESDAY, 2, 1),
        RequirementSpec(MONDAY, 1, 2),
    ]
    result = validate_schedule(
        week_start=MONDAY,
        requirements=requirements,
        shifts=shifts,
        employees=employees,
        assignments=[],
        availability={},
    )
    assert [(i.work_date, i.shift_template_id) for i in result.warnings] == [
        (MONDAY, 1),
        (TUESDAY, 2),
    ]
