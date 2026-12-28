from pydantic import BaseModel, Field, field_validator


class EmployeeCreate(BaseModel):
    display_name: str = Field(min_length=1, max_length=80)
    personal_code: str = Field(pattern=r"^\d{4}$")
    max_weekly_hours: int | None = Field(default=None, ge=1, le=80)

    @field_validator("display_name")
    @classmethod
    def display_name_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("显示名不能为空")
        return value


class EmployeeUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    max_weekly_hours: int | None = Field(default=None, ge=1, le=80)

    @field_validator("display_name")
    @classmethod
    def display_name_not_blank(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("显示名不能为空")
        return value


class PersonalCodeReset(BaseModel):
    personal_code: str = Field(pattern=r"^\d{4}$")


class EmployeeOut(BaseModel):
    id: int
    display_name: str
    is_active: bool
    max_weekly_hours: int | None
