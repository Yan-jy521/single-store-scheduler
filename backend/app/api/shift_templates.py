from typing import Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_manager
from app.core.database import get_db
from app.domain.shifts import validate_shift_definition
from app.models import Manager, ShiftTemplate
from app.schemas.shift_templates import (
    ShiftTemplateCreate,
    ShiftTemplateOut,
    ShiftTemplateUpdate,
)
from app.services import shift_templates as shift_service

router = APIRouter(prefix="/api/v1/shift-templates", tags=["shift-templates"])


def _shift_out(shift: ShiftTemplate) -> ShiftTemplateOut:
    return ShiftTemplateOut(
        id=shift.id,
        name=shift.name,
        start_time=shift.start_time,
        end_time=shift.end_time,
        crosses_midnight=shift.crosses_midnight,
        is_active=shift.is_active,
        sort_order=shift.sort_order,
        duration_minutes=validate_shift_definition(
            shift.start_time, shift.end_time, shift.crosses_midnight
        ),
    )


@router.get("", response_model=list[ShiftTemplateOut])
def list_shifts(
    include_inactive: bool = Query(default=False),
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> list[ShiftTemplateOut]:
    return [
        _shift_out(shift)
        for shift in shift_service.list_shift_templates(
            session, manager.store_id, include_inactive
        )
    ]


@router.post("", response_model=ShiftTemplateOut, status_code=status.HTTP_201_CREATED)
def create_shift(
    body: ShiftTemplateCreate,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> ShiftTemplateOut:
    shift = shift_service.create_shift_template(
        session,
        manager.store_id,
        body.name,
        body.start_time,
        body.end_time,
        body.crosses_midnight,
        body.sort_order,
    )
    return _shift_out(shift)


@router.patch("/{shift_template_id}", response_model=ShiftTemplateOut)
def update_shift(
    shift_template_id: int,
    body: ShiftTemplateUpdate,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> ShiftTemplateOut:
    changes: dict[str, Any] = {
        field: getattr(body, field) for field in body.model_fields_set
    }
    shift = shift_service.update_shift_template(
        session, manager.store_id, shift_template_id, changes
    )
    return _shift_out(shift)


@router.post("/{shift_template_id}/activate", response_model=ShiftTemplateOut)
def activate_shift(
    shift_template_id: int,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> ShiftTemplateOut:
    shift = shift_service.set_shift_template_active(
        session, manager.store_id, shift_template_id, True
    )
    return _shift_out(shift)


@router.post("/{shift_template_id}/deactivate", response_model=ShiftTemplateOut)
def deactivate_shift(
    shift_template_id: int,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> ShiftTemplateOut:
    shift = shift_service.set_shift_template_active(
        session, manager.store_id, shift_template_id, False
    )
    return _shift_out(shift)
