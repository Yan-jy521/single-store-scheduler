from dataclasses import dataclass
from datetime import date, time

from app.domain.shifts import validate_shift_definition


@dataclass(frozen=True)
class ShiftSpec:
    id: int
    name: str
    start_time: time
    end_time: time
    crosses_midnight: bool
    is_active: bool = True
    sort_order: int = 0


@dataclass(frozen=True)
class Interval:
    start_minute: int
    end_minute: int


def shift_duration_minutes(spec: ShiftSpec) -> int:
    return validate_shift_definition(
        spec.start_time, spec.end_time, spec.crosses_midnight
    )


def shift_interval(
    week_start: date, work_date: date, spec: ShiftSpec
) -> Interval:
    day_offset = (work_date - week_start).days
    start_minute = (
        day_offset * 24 * 60 + spec.start_time.hour * 60 + spec.start_time.minute
    )
    return Interval(
        start_minute=start_minute,
        end_minute=start_minute + shift_duration_minutes(spec),
    )


def intervals_overlap(a: Interval, b: Interval) -> bool:
    return a.start_minute < b.end_minute and b.start_minute < a.end_minute
