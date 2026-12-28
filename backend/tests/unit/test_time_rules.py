from datetime import date, time

from app.domain.time_rules import (
    ShiftSpec,
    intervals_overlap,
    shift_duration_minutes,
    shift_interval,
)


def make_shift(shift_id=1, start=time(8), end=time(16), crosses=False):
    return ShiftSpec(
        id=shift_id,
        name="测试班次",
        start_time=start,
        end_time=end,
        crosses_midnight=crosses,
        is_active=True,
        sort_order=shift_id,
    )


def test_overnight_interval_overlaps_next_day_but_not_adjacent_end():
    monday = date(2026, 12, 21)
    overnight = shift_interval(
        monday,
        monday,
        make_shift(start=time(22), end=time(2), crosses=True),
    )
    tuesday_early = shift_interval(
        monday,
        date(2026, 12, 22),
        make_shift(start=time(0), end=time(8)),
    )
    monday_late = shift_interval(
        monday,
        monday,
        make_shift(start=time(18), end=time(22)),
    )

    assert intervals_overlap(overnight, tuesday_early)
    assert not intervals_overlap(overnight, monday_late)


def test_interval_minutes_are_relative_to_monday_midnight():
    monday = date(2026, 12, 21)
    tuesday_shift = shift_interval(
        monday,
        date(2026, 12, 22),
        make_shift(start=time(8), end=time(16)),
    )
    assert tuesday_shift.start_minute == 24 * 60 + 8 * 60
    assert tuesday_shift.end_minute == 24 * 60 + 16 * 60
    assert shift_duration_minutes(make_shift()) == 480


def test_half_open_boundaries_touch_without_overlap():
    monday = date(2026, 12, 21)
    early = shift_interval(
        monday, monday, make_shift(1, time(8), time(16))
    )
    late = shift_interval(
        monday, monday, make_shift(2, time(16), time(22))
    )
    assert not intervals_overlap(early, late)
