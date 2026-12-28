from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rate_limit import AttemptLimiter, get_attempt_limiter
from app.schemas.public_availability import (
    AvailabilityAccessRequest,
    AvailabilityForm,
    AvailabilitySaveRequest,
    AvailabilitySubmissionOut,
    PublicAvailabilityMeta,
)
from app.services import availability as availability_service

router = APIRouter(
    prefix="/api/public/availability",
    tags=["public-availability"],
)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.get("/{token}", response_model=PublicAvailabilityMeta)
def get_availability_meta(
    token: str,
    session: Session = Depends(get_db),
) -> PublicAvailabilityMeta:
    return availability_service.get_public_availability(session, token)


@router.post("/{token}/load", response_model=AvailabilityForm)
def load_availability(
    token: str,
    body: AvailabilityAccessRequest,
    request: Request,
    session: Session = Depends(get_db),
    limiter: AttemptLimiter = Depends(get_attempt_limiter),
) -> AvailabilityForm:
    return availability_service.load_availability(
        session,
        token,
        body.employee_id,
        body.personal_code,
        _client_ip(request),
        limiter,
    )


@router.put("/{token}/responses", response_model=AvailabilitySubmissionOut)
def save_availability(
    token: str,
    body: AvailabilitySaveRequest,
    request: Request,
    session: Session = Depends(get_db),
    limiter: AttemptLimiter = Depends(get_attempt_limiter),
) -> AvailabilitySubmissionOut:
    return availability_service.save_availability(
        session,
        token,
        body.employee_id,
        body.personal_code,
        [slot.model_dump() for slot in body.slots],
        _client_ip(request),
        limiter,
    )
