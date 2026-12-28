from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_manager
from app.core.database import get_db
from app.models import Manager
from app.schemas.schedule import AssignmentCreateRequest, GenerateDraftRequest
from app.schemas.weeks import WeekWorkspaceOut
from app.services import scheduling as schedule_service
from app.services import weeks as week_service

router = APIRouter(prefix="/api/v1/weeks", tags=["schedule"])


@router.post("/{week_id}/schedule/generate", response_model=WeekWorkspaceOut)
def generate_schedule(
    week_id: int,
    body: GenerateDraftRequest,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> WeekWorkspaceOut:
    week = week_service.get_week(session, manager.store_id, week_id)
    return schedule_service.generate_week_draft(session, week.id, body.mode)


@router.post("/{week_id}/assignments", response_model=WeekWorkspaceOut)
def create_assignment(
    week_id: int,
    body: AssignmentCreateRequest,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> WeekWorkspaceOut:
    week = week_service.get_week(session, manager.store_id, week_id)
    return schedule_service.add_assignment(
        session,
        week.id,
        body.work_date,
        body.shift_template_id,
        body.employee_id,
    )


@router.delete(
    "/{week_id}/assignments/{assignment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_assignment(
    week_id: int,
    assignment_id: int,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> Response:
    week = week_service.get_week(session, manager.store_id, week_id)
    schedule_service.remove_assignment(session, week.id, assignment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
