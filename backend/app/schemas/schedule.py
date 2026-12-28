from datetime import date
from typing import Literal

from pydantic import BaseModel


class GenerateDraftRequest(BaseModel):
    mode: Literal["replace", "fill_gaps"]


class AssignmentCreateRequest(BaseModel):
    work_date: date
    shift_template_id: int
    employee_id: int


class IssueOut(BaseModel):
    code: str
    message: str
    work_date: date | None = None
    shift_template_id: int | None = None
    employee_id: int | None = None


class StaffCountOut(BaseModel):
    work_date: date
    shift_template_id: int
    assigned_count: int


class ValidationOut(BaseModel):
    blocking_errors: list[IssueOut]
    warnings: list[IssueOut]
    employee_minutes: dict[int, int]
    staff_counts: list[StaffCountOut]
