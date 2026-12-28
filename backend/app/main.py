from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.health import router as health_router
from app.api.auth import router as auth_router
from app.api.employees import router as employees_router
from app.api.shift_templates import router as shift_templates_router
from app.api.weeks import router as weeks_router
from app.api.public_availability import router as public_availability_router
from app.api.schedule import router as schedule_router
from app.api.publishing import router as publishing_router
from app.api.public_schedules import router as public_schedules_router
from app.core.errors import AppError


def create_app() -> FastAPI:
    application = FastAPI(title="Single Store Shift Scheduler")
    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(employees_router)
    application.include_router(shift_templates_router)
    application.include_router(weeks_router)
    application.include_router(public_availability_router)
    application.include_router(schedule_router)
    application.include_router(publishing_router)
    application.include_router(public_schedules_router)

    @application.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message},
        )

    return application


app = create_app()
