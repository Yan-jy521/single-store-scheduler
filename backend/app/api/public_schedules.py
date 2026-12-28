from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.public_schedule import PublicScheduleOut
from app.services import public_schedules as public_schedule_service

router = APIRouter(prefix="/api/public/schedules", tags=["public-schedules"])


def png_response(content: bytes) -> Response:
    return Response(
        content=content,
        media_type="image/png",
        headers={"Cache-Control": "no-store"},
    )


@router.get("/{token}", response_model=PublicScheduleOut)
def get_public_schedule(
    token: str,
    session: Session = Depends(get_db),
) -> PublicScheduleOut:
    return public_schedule_service.get_public_schedule(session, token)


@router.get("/{token}/image")
def get_public_schedule_image(
    token: str,
    session: Session = Depends(get_db),
) -> Response:
    return png_response(
        public_schedule_service.get_public_schedule_image(session, token)
    )
