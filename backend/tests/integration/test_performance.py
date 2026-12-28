import math
from datetime import date, time, timedelta
from time import perf_counter

from sqlalchemy import select

from app.models import (
    DraftAssignment,
    Employee,
    ScheduleWeek,
    ShiftRequirement,
    ShiftTemplate,
)


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = max(0, math.ceil(len(ordered) * fraction) - 1)
    return ordered[index]


def test_workspace_and_public_schedule_p95_under_300ms(
    owner_client, session_factory
):
    store_id = owner_client.get("/api/v1/me").json()["store_id"]
    week_start = date(2027, 2, 1)
    with session_factory() as session:
        employees = [
            Employee(
                store_id=store_id,
                display_name=f"性能员工{index + 1}",
                display_name_key=f"性能员工{index + 1}",
                personal_code_hash="unused-in-performance-test",
            )
            for index in range(25)
        ]
        shifts = [
            ShiftTemplate(
                store_id=store_id,
                name=f"班次{index + 1}",
                start_time=time(index),
                end_time=time(index + 1),
                crosses_midnight=False,
                sort_order=index + 1,
                is_active=True,
            )
            for index in range(10)
        ]
        session.add_all(employees)
        session.add_all(shifts)
        session.flush()

        week = ScheduleWeek(
            store_id=store_id,
            week_start=week_start,
            collection_status="open",
            published_version=0,
        )
        session.add(week)
        session.flush()

        requirements = []
        assignments = []
        for day_offset in range(7):
            work_date = week_start + timedelta(days=day_offset)
            for shift_index, shift in enumerate(shifts):
                requirements.append(
                    ShiftRequirement(
                        week_id=week.id,
                        work_date=work_date,
                        shift_template_id=shift.id,
                        required_count=2,
                    )
                )
                for slot in range(2):
                    employee = employees[
                        (day_offset * 20 + shift_index * 2 + slot) % 25
                    ]
                    assignments.append(
                        DraftAssignment(
                            week_id=week.id,
                            work_date=work_date,
                            shift_template_id=shift.id,
                            employee_id=employee.id,
                        )
                    )
        session.add_all(requirements)
        session.add_all(assignments)
        session.commit()
        week_id = week.id

    published = owner_client.post(
        f"/api/v1/weeks/{week_id}/publish",
        json={"acknowledge_warnings": True},
    )
    assert published.status_code == 200
    token = published.json()["week"]["schedule_path"].split("/")[-1]

    owner_client.get(f"/api/v1/weeks/{week_id}")
    owner_client.get(f"/api/public/schedules/{token}")

    workspace_times = []
    public_times = []
    for _ in range(20):
        started = perf_counter()
        assert owner_client.get(f"/api/v1/weeks/{week_id}").status_code == 200
        workspace_times.append(perf_counter() - started)

        started = perf_counter()
        assert (
            owner_client.get(f"/api/public/schedules/{token}").status_code
            == 200
        )
        public_times.append(perf_counter() - started)

    assert percentile(workspace_times, 0.95) < 0.3
    assert percentile(public_times, 0.95) < 0.3
