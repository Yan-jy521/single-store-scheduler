from datetime import date, time
from itertools import permutations

from app.domain.planner import ProposedAssignment, generate_assignments
from app.domain.time_rules import (
    ShiftSpec,
    intervals_overlap,
    shift_duration_minutes,
    shift_interval,
)
from app.domain.validation import (
    AvailabilitySnapshot,
    DraftAssignmentSpec,
    EmployeeSpec,
    RequirementSpec,
)

MONDAY = date(2026, 12, 21)
TUESDAY = date(2026, 12, 22)


def test_all_input_order_permutations_produce_same_valid_plan():
    shifts = [
        ShiftSpec(1, "早班", time(8), time(16), False, True, 1),
        ShiftSpec(2, "晚班", time(16), time(22), False, True, 2),
    ]
    employees = [
        EmployeeSpec(1, "甲", True, 600),
        EmployeeSpec(2, "乙", True, None),
        EmployeeSpec(3, "丙", True, 480),
        EmployeeSpec(4, "停用", False, None),
    ]
    requirements = [
        RequirementSpec(MONDAY, 1, 2),
        RequirementSpec(MONDAY, 2, 1),
        RequirementSpec(TUESDAY, 1, 1),
    ]
    availability = {
        1: AvailabilitySnapshot(
            True, {(MONDAY, 1): True, (TUESDAY, 1): True}
        ),
        2: AvailabilitySnapshot(
            True, {(MONDAY, 1): True, (MONDAY, 2): True}
        ),
        3: AvailabilitySnapshot(
            True, {(MONDAY, 1): True, (MONDAY, 2): True}
        ),
        4: AvailabilitySnapshot(
            True,
            {
                (MONDAY, 1): True,
                (MONDAY, 2): True,
                (TUESDAY, 1): True,
            },
        ),
    }
    existing = [
        DraftAssignmentSpec(10, TUESDAY, 1, 2),
    ]
    shift_map = {item.id: item for item in shifts}

    baseline = generate_assignments(
        week_start=MONDAY,
        requirements=requirements,
        shifts=shifts,
        employees=employees,
        availability=availability,
        existing_assignments=existing,
        mode="fill_gaps",
    )

    for employee_order in permutations(employees):
        for shift_order in permutations(shifts):
            for requirement_order in permutations(requirements):
                result = generate_assignments(
                    week_start=MONDAY,
                    requirements=requirement_order,
                    shifts=shift_order,
                    employees=employee_order,
                    availability=availability,
                    existing_assignments=existing,
                    mode="fill_gaps",
                )
                assert result == baseline
                assert_no_hard_constraint_violations(
                    result,
                    requirements,
                    shift_map,
                    employees,
                    availability,
                    existing,
                )


def assert_no_hard_constraint_violations(
    result,
    requirements,
    shift_map,
    employees,
    availability,
    existing,
):
    employee_map = {item.id: item for item in employees}
    capacity = {
        (item.work_date, item.shift_template_id): item.required_count
        for item in requirements
    }
    existing_keys = {
        (item.work_date, item.shift_template_id, item.employee_id)
        for item in existing
    }
    counts = {}
    unique = set()
    intervals_by_employee = {}
    minutes_by_employee = {}

    for assignment in result.assignments:
        key = (
            assignment.work_date,
            assignment.shift_template_id,
            assignment.employee_id,
        )
        assert key not in unique
        unique.add(key)
        slot = (assignment.work_date, assignment.shift_template_id)
        counts[slot] = counts.get(slot, 0) + 1
        employee = employee_map[assignment.employee_id]
        shift = shift_map[assignment.shift_template_id]
        if key not in existing_keys:
            assert employee.is_active
            assert shift.is_active
            assert availability[employee.id].is_available(*slot)
        minutes_by_employee[employee.id] = (
            minutes_by_employee.get(employee.id, 0)
            + shift_duration_minutes(shift)
        )
        intervals_by_employee.setdefault(employee.id, []).append(
            shift_interval(MONDAY, assignment.work_date, shift)
        )

    for slot, count in counts.items():
        assert count <= capacity[slot]
    for employee_id, minutes in minutes_by_employee.items():
        limit = employee_map[employee_id].max_weekly_minutes
        if limit is not None:
            assert minutes <= limit
        intervals = intervals_by_employee[employee_id]
        for index, first in enumerate(intervals):
            for second in intervals[index + 1 :]:
                assert not intervals_overlap(first, second)
