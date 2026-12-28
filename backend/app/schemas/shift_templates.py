from datetime import time

from pydantic import BaseModel, Field, field_validator


class ShiftTemplateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    start_time: time
    end_time: time
    crosses_midnight: bool = False
    sort_order: int = Field(default=0, ge=0)

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("班次名称不能为空")
        return stripped


class ShiftTemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    start_time: time | None = None
    end_time: time | None = None
    crosses_midnight: bool | None = None
    sort_order: int | None = Field(default=None, ge=0)

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("班次名称不能为空")
        return stripped


class ShiftTemplateOut(BaseModel):
    id: int
    name: str
    start_time: time
    end_time: time
    crosses_midnight: bool
    is_active: bool
    sort_order: int
    duration_minutes: int
