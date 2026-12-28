from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_manager
from app.core.database import get_db
from app.models import Manager
from app.schemas.weeks import (
    RequirementsReplace,
    WeekCreate,
    WeekOut,
    WeekSummary,
    WeekWorkspaceOut,
)
from app.services import weeks as week_service
from app.services import availability as availability_service
from app.services import week_copy as week_copy_service

router = APIRouter(prefix="/api/v1/weeks", tags=["weeks"])


@router.get("", response_model=list[WeekSummary])
def list_weeks(
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> list[WeekSummary]:
    return week_service.list_week_summaries(session, manager.store_id)


@router.post("", response_model=WeekOut)
def create_week(
    body: WeekCreate,
    response: Response,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> WeekOut:
    week, created = week_service.create_or_get_week(
        session, manager.store_id, body.week_start
    )
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return week_service.week_to_out(week)


@router.get("/{week_id}", response_model=WeekWorkspaceOut)
def get_week(
    week_id: int,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> WeekWorkspaceOut:
    week = week_service.get_week(session, manager.store_id, week_id)
    return week_service.get_week_workspace(session, week.id)


@router.put("/{week_id}/requirements", response_model=WeekWorkspaceOut)
def replace_requirements(
    week_id: int,
    body: RequirementsReplace,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> WeekWorkspaceOut:
    week = week_service.get_week(session, manager.store_id, week_id)
    week_service.replace_requirements(
        session,
        week.id,
        [
            week_service.RequirementInput(
                work_date=item.work_date,
                shift_template_id=item.shift_template_id,
                required_count=item.required_count,
            )
            for item in body.items
        ],
    )
    return week_service.get_week_workspace(session, week.id)


@router.post("/{week_id}/collection/open", response_model=WeekWorkspaceOut)
def open_collection(
    week_id: int,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> WeekWorkspaceOut:
    week = week_service.get_week(session, manager.store_id, week_id)
    return availability_service.open_collection(session, week.id)


@router.post("/{week_id}/collection/lock", response_model=WeekWorkspaceOut)
def lock_collection(
    week_id: int,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> WeekWorkspaceOut:
    week = week_service.get_week(session, manager.store_id, week_id)
    return availability_service.lock_collection(session, week.id)


@router.post(
    "/{week_id}/links/availability/reset",
    response_model=WeekWorkspaceOut,
)
def reset_availability_link(
    week_id: int,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> WeekWorkspaceOut:
    week = week_service.get_week(session, manager.store_id, week_id)
    return availability_service.reset_availability_token(session, week.id)


@router.post("/{week_id}/copy-previous", response_model=WeekWorkspaceOut)
def copy_previous_week(
    week_id: int,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> WeekWorkspaceOut:
    week = week_service.get_week(session, manager.store_id, week_id)
    return week_copy_service.copy_previous_published_week(session, week.id)
