from datetime import date, time
from time import perf_counter

from app.domain.planner import (
    ProposedAssignment,
    UnfilledSlot,
    generate_assignments,
)
from app.domain.time_rules import ShiftSpec
from app.domain.validation import (
    AvailabilitySnapshot,
    DraftAssignmentSpec,
    EmployeeSpec,
    RequirementSpec,
)

MONDAY = date(2026, 12, 21)
TUESDAY = date(2026, 12, 22)


def shift(shift_id, start, end, crosses=False, sort_order=None, active=True):
    return ShiftSpec(
        id=shift_id,
        name=f"班次{shift_id}",
        start_time=start,
        end_time=end,
        crosses_midnight=crosses,
        is_active=active,
        sort_order=shift_id if sort_order is None else sort_order,
    )


def available(*keys):
    return AvailabilitySnapshot(
        submitted=True,
        available={key: True for key in keys},
    )


def test_planner_prefers_least_scheduled_employee_and_is_deterministic():
    shifts = [
        shift(1, time(8), time(16), sort_order=1),
        shift(2, time(8), time(16), sort_order=2),
    ]
    employees = [
        EmployeeSpec(id=2, display_name="乙"),
        EmployeeSpec(id=1, display_name="甲"),
    ]
    requirements = [RequirementSpec(MONDAY, 1, 1)]
    existing = [
        DraftAssignmentSpec(
            id=10, work_date=TUESDAY, shift_template_id=2, employee_id=1
        )
    ]
    availability = {
        1: available((MONDAY, 1), (TUESDAY, 2)),
        2: available((MONDAY, 1)),
    }

    result1 = generate_assignments(
        week_start=MONDAY,
        requirements=requirements,
        shifts=shifts,
        employees=employees,
        availability=availability,
        existing_assignments=existing,
        mode="fill_gaps",
    )
    result2 = generate_assignments(
        week_start=MONDAY,
        requirements=requirements,
        shifts=list(reversed(shifts)),
        employees=list(reversed(employees)),
        availability=availability,
        existing_assignments=existing,
        mode="fill_gaps",
    )

    assert result1 == result2
    assert result1.assignments[0] == ProposedAssignment(MONDAY, 1, 2)
    assert ProposedAssignment(TUESDAY, 2, 1) in result1.assignments
    assert result1.unfilled_slots == []


def test_planner_leaves_gap_instead_of_violating_constraints():
    shifts = [shift(1, time(8), time(16))]
    employees = [
        EmployeeSpec(id=1, display_name="未提交"),
        EmployeeSpec(id=2, display_name="超时", max_weekly_minutes=60),
    ]
    requirements = [RequirementSpec(MONDAY, 1, 1)]
    availability = {
        1: AvailabilitySnapshot(submitted=False),
        2: available((MONDAY, 1)),
    }

    result = generate_assignments(
        week_start=MONDAY,
        requirements=requirements,
        shifts=shifts,
        employees=employees,
        availability=availability,
        mode="replace",
    )

    assert result.assignments == []
    assert result.unfilled_slots == [UnfilledSlot(MONDAY, 1, 1)]


def test_overnight_overlap_and_inactive_shift_are_not_assigned():
    shifts = [
        shift(1, time(22), time(2), crosses=True),
        shift(2, time(0), time(8)),
        shift(3, time(8), time(16), active=False),
    ]
    employees = [EmployeeSpec(id=1, display_name="甲")]
    requirements = [
        RequirementSpec(MONDAY, 1, 1),
        RequirementSpec(TUESDAY, 2, 1),
        RequirementSpec(TUESDAY, 3, 1),
    ]
    availability = {1: available((MONDAY, 1), (TUESDAY, 2), (TUESDAY, 3))}

    result = generate_assignments(
        week_start=MONDAY,
        requirements=requirements,
        shifts=shifts,
        employees=employees,
        availability=availability,
        mode="replace",
    )

    assert result.assignments == [ProposedAssignment(MONDAY, 1, 1)]
    assert result.unfilled_slots == [
        UnfilledSlot(TUESDAY, 2, 1),
        UnfilledSlot(TUESDAY, 3, 1),
    ]


def test_maximum_25_by_10_case_finishes_under_two_seconds():
    shifts = [
        shift(index + 1, time(index), time(index + 1), sort_order=index)
        for index in range(10)
    ]
    employees = [
        EmployeeSpec(id=index + 1, display_name=f"员工{index + 1}")
        for index in range(25)
    ]
    requirements = []
    slots = []
    for day_offset in range(7):
        work_date = date.fromordinal(MONDAY.toordinal() + day_offset)
        for shift_spec in shifts:
            requirements.append(
                RequirementSpec(work_date, shift_spec.id, 2)
            )
            slots.append((work_date, shift_spec.id))
    availability = {}
    for employee in employees:
        availability[employee.id] = available(*slots)

    started = perf_counter()
    result = generate_assignments(
        week_start=MONDAY,
        requirements=requirements,
        shifts=shifts,
        employees=employees,
        availability=availability,
        mode="replace",
    )
    elapsed = perf_counter() - started

    assert elapsed < 2.0
    assert len(result.assignments) == min(
        sum(item.required_count for item in requirements), 25 * 7
    )
