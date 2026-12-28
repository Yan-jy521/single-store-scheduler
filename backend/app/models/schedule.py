from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ScheduleWeek(Base):
    __tablename__ = "schedule_weeks"
    __table_args__ = (
        UniqueConstraint("store_id", "week_start", name="uq_week_store_start"),
        CheckConstraint(
            "collection_status IN ('open', 'locked')",
            name="ck_week_collection_status",
        ),
        CheckConstraint("published_version >= 0", name="ck_week_published_version"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    week_start: Mapped[date] = mapped_column(Date, nullable=False)
    collection_status: Mapped[str] = mapped_column(
        String(6), nullable=False, default="open", server_default="open"
    )
    availability_token: Mapped[str | None] = mapped_column(
        String(128), unique=True
    )
    schedule_token: Mapped[str | None] = mapped_column(String(128), unique=True)
    published_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    draft_updated_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class ShiftRequirement(Base):
    __tablename__ = "shift_requirements"
    __table_args__ = (
        UniqueConstraint(
            "week_id",
            "work_date",
            "shift_template_id",
            name="uq_requirement_slot",
        ),
        CheckConstraint(
            "required_count >= 0 AND required_count <= 25",
            name="ck_requirement_count",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    week_id: Mapped[int] = mapped_column(
        ForeignKey("schedule_weeks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    shift_template_id: Mapped[int] = mapped_column(
        ForeignKey("shift_templates.id", ondelete="RESTRICT"), nullable=False
    )
    required_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class AvailabilityResponse(Base):
    __tablename__ = "availability_responses"
    __table_args__ = (
        UniqueConstraint("week_id", "employee_id", name="uq_availability_week_employee"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    week_id: Mapped[int] = mapped_column(
        ForeignKey("schedule_weeks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    slots_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )


class DraftAssignment(Base):
    __tablename__ = "draft_assignments"
    __table_args__ = (
        UniqueConstraint(
            "week_id",
            "work_date",
            "shift_template_id",
            "employee_id",
            name="uq_draft_assignment_slot",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    week_id: Mapped[int] = mapped_column(
        ForeignKey("schedule_weeks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    shift_template_id: Mapped[int] = mapped_column(
        ForeignKey("shift_templates.id", ondelete="RESTRICT"), nullable=False
    )
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )


class PublishedSnapshot(Base):
    __tablename__ = "published_snapshots"
    __table_args__ = (
        UniqueConstraint("week_id", "version", name="uq_snapshot_week_version"),
        CheckConstraint("version >= 1", name="ck_snapshot_version"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    week_id: Mapped[int] = mapped_column(
        ForeignKey("schedule_weeks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    signature_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
