from datetime import time

import pytest

from app.domain.shifts import validate_shift_definition


def test_same_day_duration():
    assert validate_shift_definition(time(8), time(16), False) == 480


def test_cross_midnight_duration():
    assert validate_shift_definition(time(22), time(2), True) == 240


@pytest.mark.parametrize(
    ("start", "end", "crosses_midnight"),
    [
        (time(8), time(8), False),
        (time(16), time(8), False),
        (time(22), time(23), True),
        (time(8), time(8), True),
    ],
)
def test_invalid_shift_definitions_raise(start, end, crosses_midnight):
    with pytest.raises(ValueError):
        validate_shift_definition(start, end, crosses_midnight)
