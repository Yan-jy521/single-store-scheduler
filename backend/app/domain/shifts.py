from datetime import time


def validate_shift_definition(
    start: time, end: time, crosses_midnight: bool
) -> int:
    start_minutes = start.hour * 60 + start.minute
    end_minutes = end.hour * 60 + end.minute
    if crosses_midnight:
        if end_minutes >= start_minutes:
            raise ValueError("跨日班次的结束时刻必须早于开始时刻")
        duration = 24 * 60 - start_minutes + end_minutes
    else:
        if end_minutes <= start_minutes:
            raise ValueError("同日班次的结束时间必须晚于开始时间")
        duration = end_minutes - start_minutes
    if not 0 < duration <= 24 * 60:
        raise ValueError("班次时长必须在 1 分钟到 24 小时之间")
    return duration
