from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Literal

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


@dataclass(frozen=True)
class ProposedAssignment:
    work_date: date
    shift_template_id: int
    employee_id: int


@dataclass(frozen=True)
class UnfilledSlot:
    work_date: date
    shift_template_id: int
    missing_count: int


@dataclass(frozen=True)
class PlannerResult:
    assignments: list[ProposedAssignment]
    unfilled_slots: list[UnfilledSlot]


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


def _assignment_sort_key(
    assignment: ProposedAssignment, shift_map: Mapping[int, ShiftSpec]
):
    shift = shift_map.get(assignment.shift_template_id)
    return (
        assignment.work_date,
        shift.sort_order if shift is not None else 10**9,
        assignment.shift_template_id,
        assignment.employee_id,
    )


def generate_assignments(
    *,
    week_start: date,
    requirements: Sequence[RequirementSpec],
    shifts: Mapping[int, ShiftSpec] | Iterable[ShiftSpec],
    employees: Mapping[int, EmployeeSpec] | Iterable[EmployeeSpec],
    availability: Mapping[int, AvailabilitySnapshot],
    existing_assignments: Sequence[DraftAssignmentSpec] = (),
    mode: Literal["replace", "fill_gaps"],
) -> PlannerResult:
    if mode not in {"replace", "fill_gaps"}:
        raise ValueError("mode must be 'replace' or 'fill_gaps'")

    shift_map = _to_shift_map(shifts)
    employee_map = _to_employee_map(employees)

    if mode == "fill_gaps":
        assignments = [
            ProposedAssignment(
                work_date=item.work_date,
                shift_template_id=item.shift_template_id,
                employee_id=item.employee_id,
            )
            for item in existing_assignments
        ]
    else:
        assignments = []
    assignments.sort(key=lambda item: _assignment_sort_key(item, shift_map))

    occupied: Counter[tuple[date, int]] = Counter()
    assigned_keys: set[tuple[date, int, int]] = set()
    employee_minutes: dict[int, int] = {
        employee_id: 0 for employee_id in employee_map
    }
    intervals_by_employee: defaultdict[int, list] = defaultdict(list)

    for assignment in assignments:
        slot = (assignment.work_date, assignment.shift_template_id)
        occupied[slot] += 1
        assigned_keys.add(
            (assignment.work_date, assignment.shift_template_id, assignment.employee_id)
        )
        shift = shift_map.get(assignment.shift_template_id)
        if shift is not None:
            if assignment.employee_id in employee_minutes:
                employee_minutes[assignment.employee_id] += shift_duration_minutes(
                    shift
                )
            intervals_by_employee[assignment.employee_id].append(
                shift_interval(week_start, assignment.work_date, shift)
            )

    remaining: list[tuple[date, int]] = []
    for requirement in requirements:
        slot = (requirement.work_date, requirement.shift_template_id)
        missing = max(0, requirement.required_count - occupied.get(slot, 0))
        remaining.extend([slot] * missing)

    def slot_sort_key(slot: tuple[date, int]):
        shift = shift_map.get(slot[1])
        return (
            slot[0],
            shift.sort_order if shift is not None else 10**9,
            slot[1],
        )

    remaining.sort(key=slot_sort_key)

    while remaining:
        best_index: int | None = None
        best_score: tuple[int, date, int, int] | None = None
        best_employee_id: int | None = None

        for index, slot in enumerate(remaining):
            work_date, shift_id = slot
            shift = shift_map.get(shift_id)
            if shift is None or not shift.is_active:
                continue
            duration = shift_duration_minutes(shift)
            candidate_interval = shift_interval(week_start, work_date, shift)
            candidates: list[tuple[int, int]] = []

            for employee_id, employee in employee_map.items():
                if not employee.is_active:
                    continue
                snapshot = availability.get(employee_id)
                if snapshot is None or not snapshot.is_available(work_date, shift_id):
                    continue
                if (work_date, shift_id, employee_id) in assigned_keys:
                    continue
                current_minutes = employee_minutes.get(employee_id, 0)
                if (
                    employee.max_weekly_minutes is not None
                    and current_minutes + duration > employee.max_weekly_minutes
                ):
                    continue
                if any(
                    intervals_overlap(candidate_interval, existing)
                    for existing in intervals_by_employee.get(employee_id, ())
                ):
                    continue
                candidates.append((current_minutes, employee_id))

            if not candidates:
                continue
            candidates.sort()
            score = (
                len(candidates),
                work_date,
                shift.sort_order,
                shift.id,
            )
            if best_score is None or score < best_score:
                best_index = index
                best_score = score
                best_employee_id = candidates[0][1]

        if best_index is None or best_employee_id is None:
            break

        work_date, shift_id = remaining.pop(best_index)
        shift = shift_map[shift_id]
        assignments.append(
            ProposedAssignment(
                work_date=work_date,
                shift_template_id=shift_id,
                employee_id=best_employee_id,
            )
        )
        assigned_keys.add((work_date, shift_id, best_employee_id))
        occupied[(work_date, shift_id)] += 1
        employee_minutes[best_employee_id] = (
            employee_minutes.get(best_employee_id, 0)
            + shift_duration_minutes(shift)
        )
        intervals_by_employee[best_employee_id].append(
            shift_interval(week_start, work_date, shift)
        )

    assignments.sort(key=lambda item: _assignment_sort_key(item, shift_map))
    unfilled_counter = Counter(remaining)
    unfilled_slots = [
        UnfilledSlot(
            work_date=work_date,
            shift_template_id=shift_id,
            missing_count=missing_count,
        )
        for (work_date, shift_id), missing_count in sorted(
            unfilled_counter.items(), key=lambda pair: slot_sort_key(pair[0])
        )
    ]
    return PlannerResult(
        assignments=assignments,
        unfilled_slots=unfilled_slots,
    )
