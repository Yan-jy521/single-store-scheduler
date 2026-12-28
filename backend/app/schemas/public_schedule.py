from pydantic import BaseModel


class PublicScheduleEmployeeRef(BaseModel):
    employee_id: int
    display_name: str


class PublicScheduleShiftOut(BaseModel):
    shift_template_id: int
    name: str
    start_time: str
    end_time: str
    crosses_midnight: bool
    employees: list[PublicScheduleEmployeeRef]


class PublicScheduleDayOut(BaseModel):
    date: str
    shifts: list[PublicScheduleShiftOut]


class PublicScheduleAssignmentOut(BaseModel):
    date: str
    shift_template_id: int
    shift_name: str
    start_time: str
    end_time: str
    crosses_midnight: bool


class PublicScheduleEmployeeOut(BaseModel):
    employee_id: int
    display_name: str
    total_minutes: int
    assignments: list[PublicScheduleAssignmentOut]


class PublicScheduleOut(BaseModel):
    store_name: str
    week_start: str
    version: int
    published_at: str
    days: list[PublicScheduleDayOut]
    employees: list[PublicScheduleEmployeeOut]
