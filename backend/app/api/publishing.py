from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_manager
from app.core.database import get_db
from app.models import Manager
from app.schemas.publishing import PublishRequest
from app.schemas.weeks import WeekWorkspaceOut
from app.services import publishing as publishing_service
from app.services import weeks as week_service
from app.services import public_schedules as public_schedule_service
from app.api.public_schedules import png_response

router = APIRouter(prefix="/api/v1/weeks", tags=["publishing"])


@router.post("/{week_id}/publish", response_model=WeekWorkspaceOut)
def publish_week(
    week_id: int,
    body: PublishRequest,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> WeekWorkspaceOut:
    week = week_service.get_week(session, manager.store_id, week_id)
    return publishing_service.publish_week(
        session, week.id, body.acknowledge_warnings
    )


@router.post(
    "/{week_id}/links/schedule/reset",
    response_model=WeekWorkspaceOut,
)
def reset_schedule_link(
    week_id: int,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> WeekWorkspaceOut:
    week = week_service.get_week(session, manager.store_id, week_id)
    return publishing_service.reset_schedule_token(session, week.id)


@router.get("/{week_id}/image")
def get_schedule_image(
    week_id: int,
    manager: Manager = Depends(get_current_manager),
    session: Session = Depends(get_db),
) -> Response:
    week = week_service.get_week(session, manager.store_id, week_id)
    return png_response(
        public_schedule_service.get_schedule_image_for_week(session, week.id)
    )
