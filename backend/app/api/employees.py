from typing import Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_manager
from app.core.database import get_db
from app.models import Employee, Manager
from app.schemas.employees import (
    EmployeeCreate,
    EmployeeOut,
    EmployeeUpdate,
    PersonalCodeReset,
)
from app.services import employees as employee_service

router = APIRouter(prefix="/api/v1/employees", tags=["employees"])


def _employee_out(employee: Employee) -> EmployeeOut:
    return EmployeeOut(
        id=employee.id,
        display_name=employee.display_name,
        is_active=employee.is_active,
        max_weekly_hours=(
            employee.max_weekly_minutes // 60
            if employee.max_weekly_minutes is not None
            else None
        ),
    )


@router.get("", response_model=list[EmployeeOut])
def list_employees(
    include_inactive: bool = Query(default=False),
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> list[EmployeeOut]:
    return [
        _employee_out(employee)
        for employee in employee_service.list_employees(
            session, manager.store_id, include_inactive
        )
    ]


@router.post("", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED)
def create_employee(
    body: EmployeeCreate,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> EmployeeOut:
    employee = employee_service.create_employee(
        session,
        manager.store_id,
        body.display_name,
        body.personal_code,
        body.max_weekly_hours,
    )
    return _employee_out(employee)


@router.patch("/{employee_id}", response_model=EmployeeOut)
def update_employee(
    employee_id: int,
    body: EmployeeUpdate,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> EmployeeOut:
    changes: dict[str, Any] = {
        field: getattr(body, field) for field in body.model_fields_set
    }
    employee = employee_service.update_employee(
        session, manager.store_id, employee_id, changes
    )
    return _employee_out(employee)


@router.post("/{employee_id}/reset-code", response_model=EmployeeOut)
def reset_code(
    employee_id: int,
    body: PersonalCodeReset,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> EmployeeOut:
    employee = employee_service.reset_personal_code(
        session, manager.store_id, employee_id, body.personal_code
    )
    return _employee_out(employee)


@router.post("/{employee_id}/activate", response_model=EmployeeOut)
def activate_employee(
    employee_id: int,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> EmployeeOut:
    employee = employee_service.set_employee_active(
        session, manager.store_id, employee_id, True
    )
    return _employee_out(employee)


@router.post("/{employee_id}/deactivate", response_model=EmployeeOut)
def deactivate_employee(
    employee_id: int,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> EmployeeOut:
    employee = employee_service.set_employee_active(
        session, manager.store_id, employee_id, False
    )
    return _employee_out(employee)
