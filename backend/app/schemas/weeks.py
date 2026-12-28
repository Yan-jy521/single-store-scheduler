from datetime import date, datetime
from pydantic import BaseModel, Field

from app.schemas.auth import StoreOut
from app.schemas.schedule import ValidationOut
from app.schemas.shift_templates import ShiftTemplateOut


class WeekCreate(BaseModel):
    week_start: date


class RequirementItem(BaseModel):
    work_date: date
    shift_template_id: int
    required_count: int = Field(ge=0, le=25)


class RequirementsReplace(BaseModel):
    items: list[RequirementItem] = Field(default_factory=list, max_length=100)


class RequirementOut(BaseModel):
    work_date: date
    shift_template_id: int
    required_count: int


class WeekOut(BaseModel):
    id: int
    week_start: date
    collection_status: str
    availability_path: str | None
    schedule_path: str | None
    published_version: int
    published_at: datetime | None
    draft_updated_at: datetime | None
    is_dirty: bool = False


class WeekSummary(BaseModel):
    id: int
    week_start: date
    collection_status: str
    has_draft: bool
    published_version: int
    published_at: datetime | None
    draft_updated_at: datetime | None


class WorkspaceEmployeeOut(BaseModel):
    id: int
    display_name: str
    is_active: bool
    max_weekly_hours: int | None


class AvailabilityStatusOut(BaseModel):
    employee_id: int
    display_name: str
    submitted: bool
    submitted_at: datetime | None


class DraftAssignmentOut(BaseModel):
    id: int
    work_date: date
    shift_template_id: int
    employee_id: int


class WeekWorkspaceOut(BaseModel):
    store: StoreOut
    week: WeekOut
    employees: list[WorkspaceEmployeeOut]
    shift_templates: list[ShiftTemplateOut]
    requirements: list[RequirementOut]
    availability: list[AvailabilityStatusOut]
    draft_assignments: list[DraftAssignmentOut]
    validation: ValidationOut | None = None
