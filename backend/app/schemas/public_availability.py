from datetime import date, datetime, time

from pydantic import BaseModel, Field


class PublicShiftOut(BaseModel):
    id: int
    name: str
    start_time: time
    end_time: time
    crosses_midnight: bool
    duration_minutes: int


class PublicEmployeeOut(BaseModel):
    id: int
    display_name: str


class PublicAvailabilityMeta(BaseModel):
    store_name: str
    week_start: date
    week_end: date
    locked: bool
    shifts: list[PublicShiftOut]
    employees: list[PublicEmployeeOut]


class AvailabilityAccessRequest(BaseModel):
    employee_id: int
    personal_code: str = Field(pattern=r"^\d{4}$")


class AvailabilitySlot(BaseModel):
    date: date
    shift_template_id: int
    available: bool


class AvailabilitySaveRequest(AvailabilityAccessRequest):
    slots: list[AvailabilitySlot] = Field(default_factory=list, max_length=100)


class AvailabilitySlotOut(BaseModel):
    date: date
    shift_template_id: int
    available: bool


class AvailabilityForm(BaseModel):
    store_name: str
    week_start: date
    week_end: date
    locked: bool
    employee_id: int
    display_name: str
    shifts: list[PublicShiftOut]
    slots: list[AvailabilitySlotOut]
    submitted: bool
    submitted_at: datetime | None


class AvailabilitySubmissionOut(BaseModel):
    employee_id: int
    display_name: str
    submitted_at: datetime
    slots: list[AvailabilitySlotOut]
