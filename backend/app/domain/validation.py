from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date

from app.domain.time_rules import (
    ShiftSpec,
    intervals_overlap,
    shift_duration_minutes,
    shift_interval,
)


@dataclass(frozen=True)
class RequirementSpec:
    work_date: date
    shift_template_id: int
    required_count: int


@dataclass(frozen=True)
class EmployeeSpec:
    id: int
    display_name: str
    is_active: bool = True
    max_weekly_minutes: int | None = None


@dataclass(frozen=True)
class DraftAssignmentSpec:
    id: int | None
    work_date: date
    shift_template_id: int
    employee_id: int


@dataclass(frozen=True)
class AvailabilitySnapshot:
    submitted: bool = False
    available: Mapping[tuple[date, int], bool] = field(default_factory=dict)

    def is_available(self, work_date: date, shift_template_id: int) -> bool:
        return self.submitted and bool(
            self.available.get((work_date, shift_template_id), False)
        )


@dataclass(frozen=True)
class Issue:
    code: str
    message: str
    work_date: date | None = None
    shift_template_id: int | None = None
    employee_id: int | None = None


@dataclass(frozen=True)
class ValidationResult:
    blocking_errors: tuple[Issue, ...] = ()
    warnings: tuple[Issue, ...] = ()
    employee_minutes: Mapping[int, int] = field(default_factory=dict)
    staff_counts: Mapping[tuple[date, int], int] = field(default_factory=dict)


def _to_shift_map(
    shifts: Mapping[int, ShiftSpec] | Iterable[ShiftSpec],
) -> dict[int, ShiftSpec]:
    if isinstance(shifts, Mapping):
        return dict(shifts)
    return {shift.id: shift for shift in shifts}


def _to_employee_map(
    employees: Mapping[int, EmployeeSpec] | Iterable[EmployeeSpec],
) -> dict[int, EmployeeSpec]:
    if isinstance(employees, Mapping):
        return dict(employees)
    return {employee.id: employee for employee in employees}


def _issue_sort_key(issue: Issue):
    return (
        issue.work_date or date.min,
        issue.shift_template_id if issue.shift_template_id is not None else -1,
        issue.employee_id if issue.employee_id is not None else -1,
        issue.code,
    )


def _dedupe_and_sort(issues: Iterable[Issue]) -> tuple[Issue, ...]:
    unique: dict[tuple, Issue] = {}
    for issue in issues:
        key = (
            issue.code,
            issue.work_date,
            issue.shift_template_id,
            issue.employee_id,
        )
        unique.setdefault(key, issue)
    return tuple(sorted(unique.values(), key=_issue_sort_key))


def validate_schedule(
    *,
    week_start: date,
    requirements: Sequence[RequirementSpec],
    shifts: Mapping[int, ShiftSpec] | Iterable[ShiftSpec],
    employees: Mapping[int, EmployeeSpec] | Iterable[EmployeeSpec],
    assignments: Sequence[DraftAssignmentSpec],
    availability: Mapping[int, AvailabilitySnapshot],
) -> ValidationResult:
    shift_map = _to_shift_map(shifts)
    employee_map = _to_employee_map(employees)
    blocking: list[Issue] = []
    warnings: list[Issue] = []

    staff_counts: dict[tuple[date, int], int] = {
        (requirement.work_date, requirement.shift_template_id): 0
        for requirement in requirements
    }
    requirements_by_slot = {
        (requirement.work_date, requirement.shift_template_id): requirement
        for requirement in requirements
    }
    referenced_requirement_slots = set(requirements_by_slot)
    employee_minutes = {employee_id: 0 for employee_id in employee_map}

    assignment_keys: list[tuple[date, int, int]] = []
    seen_assignments: set[tuple[date, int, int]] = set()
    for assignment in assignments:
        key3 = (
            assignment.work_date,
            assignment.shift_template_id,
            assignment.employee_id,
        )
        if key3 in seen_assignments:
            blocking.append(
                Issue(
                    code="DUPLICATE_ASSIGNMENT",
                    message="同一员工在同一班次被重复安排",
                    work_date=assignment.work_date,
                    shift_template_id=assignment.shift_template_id,
                    employee_id=assignment.employee_id,
                )
            )
        else:
            seen_assignments.add(key3)
            assignment_keys.append(key3)

        slot = (assignment.work_date, assignment.shift_template_id)
        staff_counts[slot] = staff_counts.get(slot, 0) + 1
        shift = shift_map.get(assignment.shift_template_id)
        if shift is not None and assignment.employee_id in employee_minutes:
            employee_minutes[assignment.employee_id] += shift_duration_minutes(shift)

    for slot, count in staff_counts.items():
        shift = shift_map.get(slot[1])
        if (
            slot in referenced_requirement_slots or count > 0
        ) and (shift is None or not shift.is_active):
            warnings.append(
                Issue(
                    code="SHIFT_INACTIVE",
                    message="班次已停用或不存在",
                    work_date=slot[0],
                    shift_template_id=slot[1],
                )
            )

    for work_date, shift_id, employee_id in assignment_keys:
        employee = employee_map.get(employee_id)
        if employee is None or not employee.is_active:
            warnings.append(
                Issue(
                    code="EMPLOYEE_INACTIVE",
                    message="员工已停用或不存在",
                    work_date=work_date,
                    shift_template_id=shift_id,
                    employee_id=employee_id,
                )
            )
        snapshot = availability.get(employee_id)
        if snapshot is None or not snapshot.is_available(work_date, shift_id):
            warnings.append(
                Issue(
                    code="UNAVAILABLE_OR_UNSUBMITTED",
                    message="员工未提交或该时段不可用",
                    work_date=work_date,
                    shift_template_id=shift_id,
                    employee_id=employee_id,
                )
            )

    grouped: dict[int, list[tuple[date, int]]] = {}
    for work_date, shift_id, employee_id in assignment_keys:
        grouped.setdefault(employee_id, []).append((work_date, shift_id))

    for employee_id, employee_assignments in grouped.items():
        unique_slots = list(dict.fromkeys(employee_assignments))
        for index, (date_a, shift_a) in enumerate(unique_slots):
            spec_a = shift_map.get(shift_a)
            if spec_a is None:
                continue
            interval_a = shift_interval(week_start, date_a, spec_a)
            for date_b, shift_b in unique_slots[index + 1 :]:
                spec_b = shift_map.get(shift_b)
                if spec_b is None:
                    continue
                interval_b = shift_interval(week_start, date_b, spec_b)
                if intervals_overlap(interval_a, interval_b):
                    first_date = min(date_a, date_b)
                    first_shift = shift_a if (date_a, shift_a) == min(
                        (date_a, shift_a), (date_b, shift_b)
                    ) else shift_b
                    blocking.append(
                        Issue(
                            code="OVERLAPPING_ASSIGNMENT",
                            message="同一员工存在时间重叠的班次",
                            work_date=first_date,
                            shift_template_id=first_shift,
                            employee_id=employee_id,
                        )
                    )

    for slot, requirement in requirements_by_slot.items():
        count = staff_counts.get(slot, 0)
        if count < requirement.required_count:
            warnings.append(
                Issue(
                    code="UNDERSTAFFED",
                    message="班次人数不足",
                    work_date=slot[0],
                    shift_template_id=slot[1],
                )
            )
        elif count > requirement.required_count:
            warnings.append(
                Issue(
                    code="OVERSTAFFED",
                    message="班次人数超出需求",
                    work_date=slot[0],
                    shift_template_id=slot[1],
                )
            )

    for slot, count in staff_counts.items():
        if slot not in requirements_by_slot and count > 0:
            warnings.append(
                Issue(
                    code="OVERSTAFFED",
                    message="班次人数超出需求",
                    work_date=slot[0],
                    shift_template_id=slot[1],
                )
            )

    for employee_id, employee in employee_map.items():
        if (
            employee.max_weekly_minutes is not None
            and employee_minutes[employee_id] > employee.max_weekly_minutes
        ):
            warnings.append(
                Issue(
                    code="OVER_WEEKLY_HOURS",
                    message="员工预计周工时超过上限",
                    employee_id=employee_id,
                )
            )

    return ValidationResult(
        blocking_errors=_dedupe_and_sort(blocking),
        warnings=_dedupe_and_sort(warnings),
        employee_minutes=employee_minutes,
        staff_counts=staff_counts,
    )
