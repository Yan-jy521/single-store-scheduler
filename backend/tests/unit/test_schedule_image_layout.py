from io import BytesIO
from pathlib import Path
from time import perf_counter

import pytest
from PIL import Image

from app.services.schedule_image import layout_schedule, render_schedule_png


def find_cjk_font() -> Path:
    candidates = [
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/wqy-zenhei/wqy-zenhei.ttc"),
        Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    fonts_root = Path("/usr/share/fonts")
    if fonts_root.exists():
        for candidate in fonts_root.rglob("*.ttc"):
            if "cjk" in candidate.name.lower() or "wqy" in candidate.name.lower():
                return candidate
    pytest.fail("CJK font is not installed in the test image")


@pytest.fixture(scope="session")
def cjk_font() -> Path:
    return find_cjk_font()


def make_snapshot(days=7, shifts=10, employees_per_shift=2):
    shift_defs = [
        {
            "shift_template_id": index + 1,
            "name": f"班次{index + 1}",
            "start_time": f"{index:02d}:00",
            "end_time": f"{index + 1:02d}:00",
            "crosses_midnight": False,
            "required_count": employees_per_shift,
        }
        for index in range(shifts)
    ]
    day_items = []
    assignments = {employee_id: [] for employee_id in range(1, 26)}
    for day_index in range(days):
        day = f"2026-12-{21 + day_index:02d}"
        day_shifts = []
        for shift in shift_defs:
            selected = [
                ((day_index * shifts + shift["shift_template_id"] + offset) % 25) + 1
                for offset in range(employees_per_shift)
            ]
            day_shifts.append(
                {
                    **shift,
                    "employees": [
                        {"employee_id": employee_id, "display_name": f"员工{employee_id:02d}"}
                        for employee_id in selected
                    ],
                }
            )
            for employee_id in selected:
                assignments[employee_id].append(
                    {
                        "date": day,
                        "shift_template_id": shift["shift_template_id"],
                    }
                )
        day_items.append({"date": day, "shifts": day_shifts})

    return {
        "store_name": "转角奶茶店",
        "week_start": "2026-12-21",
        "version": 3,
        "published_at": "2026-12-20T18:30:00+08:00",
        "days": day_items,
        "employees": [
            {
                "employee_id": employee_id,
                "display_name": f"员工{employee_id:02d}",
                "total_minutes": len(items) * 60,
                "assignments": items,
            }
            for employee_id, items in assignments.items()
        ],
    }


def rectangles_overlap(a, b) -> bool:
    return not (
        a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]
    )


def test_layout_never_exceeds_bounds_for_25_employees_and_10_shifts(cjk_font):
    snapshot = make_snapshot()
    plan = layout_schedule(snapshot, cjk_font, width=1080)

    assert plan.width == 1080
    assert plan.height > 1080
    assert all(
        item.x >= 0
        and item.x + item.width <= 1080
        and item.y >= 0
        and item.y + item.height <= plan.height
        for item in plan.items
    )
    for index, first in enumerate(plan.items):
        for second in plan.items[index + 1 :]:
            assert not rectangles_overlap(first.bbox, second.bbox)


def test_layout_rejects_impossible_width(cjk_font):
    with pytest.raises(ValueError):
        layout_schedule(make_snapshot(days=1, shifts=1), cjk_font, width=200)


def test_render_png_has_expected_signature_and_width(cjk_font):
    data = render_schedule_png(
        make_snapshot(days=1, shifts=2, employees_per_shift=1),
        font_path=cjk_font,
    )
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    image = Image.open(BytesIO(data))
    assert image.format == "PNG"
    assert image.width == 1080


def test_render_png_25_by_10_under_two_seconds(cjk_font):
    snapshot = make_snapshot()
    started = perf_counter()
    data = render_schedule_png(snapshot, font_path=cjk_font)
    elapsed = perf_counter() - started

    assert data.startswith(b"\x89PNG")
    assert elapsed < 2.0
