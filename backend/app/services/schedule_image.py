import math
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.core.config import get_settings

BACKGROUND = "#F4F7F3"
TEXT_PRIMARY = "#17372D"
TEXT_MUTED = "#536A62"
ACCENT = "#2E7D63"
CARD_FILL = "#FFFFFF"
CARD_BORDER = "#D7E3DE"
DAY_FILL = "#DDEEE6"


@dataclass(frozen=True)
class TextItem:
    text: str
    x: int
    y: int
    width: int
    height: int
    font_size: int
    color: str
    kind: str

    @property
    def bbox(self) -> tuple[int, int, int, int]:
        return (self.x, self.y, self.x + self.width, self.y + self.height)


@dataclass(frozen=True)
class BoxItem:
    x: int
    y: int
    width: int
    height: int
    fill: str
    border: str | None = None
    radius: int = 0


@dataclass(frozen=True)
class LayoutPlan:
    width: int
    height: int
    items: tuple[TextItem, ...]
    boxes: tuple[BoxItem, ...]


def resolve_font_path(font_path: Path | None = None) -> Path:
    if font_path is not None:
        path = Path(font_path)
        if not path.is_file():
            raise FileNotFoundError(f"CJK font not found: {path}")
        return path

    configured = Path(get_settings().font_path)
    candidates = [
        configured,
        Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
        Path("/usr/share/fonts/wqy-zenhei/wqy-zenhei.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/noto/NotoSansCJK-Regular.ttc"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate

    for root in [Path("/usr/share/fonts"), Path("/usr/local/share/fonts")]:
        if not root.exists():
            continue
        for candidate in root.rglob("*"):
            if not candidate.is_file():
                continue
            lowered = candidate.name.lower()
            if lowered.endswith((".ttc", ".ttf", ".otf")) and any(
                token in lowered for token in ("wqy", "cjk", "noto")
            ):
                return candidate
    raise FileNotFoundError("No CJK font is installed")


def _font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size=size)


def _wrap_text(
    text: str, font: ImageFont.FreeTypeFont, max_width: int
) -> list[str]:
    if not text:
        return [""]
    lines: list[str] = []
    current = ""
    for char in text:
        if char == "\n":
            lines.append(current)
            current = ""
            continue
        candidate = current + char
        if current and font.getlength(candidate) > max_width:
            lines.append(current)
            current = char
        else:
            current = candidate
    if current or not lines:
        lines.append(current)
    if any(font.getlength(line) > max_width for line in lines):
        raise ValueError("text width is too narrow for the chosen font")
    return lines


def _wrapped_item(
    *,
    text: str,
    x: int,
    y: int,
    width: int,
    font: ImageFont.FreeTypeFont,
    font_size: int,
    line_height: int,
    color: str,
    kind: str,
) -> tuple[TextItem, int]:
    lines = _wrap_text(text, font, width)
    height = len(lines) * line_height
    return (
        TextItem(
            text="\n".join(lines),
            x=x,
            y=y,
            width=width,
            height=height,
            font_size=font_size,
            color=color,
            kind=kind,
        ),
        height,
    )


def layout_schedule(
    snapshot: dict,
    font_path: Path,
    width: int = 1080,
) -> LayoutPlan:
    if width < 600:
        raise ValueError("schedule image width must be at least 600 pixels")
    font_path = Path(font_path)
    if not font_path.is_file():
        raise FileNotFoundError(f"CJK font not found: {font_path}")

    header_font = _font(font_path, 42)
    meta_font = _font(font_path, 22)
    day_font = _font(font_path, 28)
    shift_font = _font(font_path, 24)
    employee_font = _font(font_path, 22)
    empty_font = _font(font_path, 20)

    padding = 48
    content_width = width - padding * 2
    items: list[TextItem] = []
    boxes: list[BoxItem] = []
    y = 44

    store_name = str(snapshot.get("store_name", "未命名门店"))
    store_item, height = _wrapped_item(
        text=store_name,
        x=padding,
        y=y,
        width=content_width,
        font=header_font,
        font_size=42,
        line_height=54,
        color=TEXT_PRIMARY,
        kind="store",
    )
    items.append(store_item)
    y += height + 10

    week_start = str(snapshot.get("week_start", ""))
    week_end = ""
    days = snapshot.get("days") or []
    if days:
        last_date = str(days[-1].get("date", ""))
        week_end = last_date
    week_text = f"{week_start} 至 {week_end} · 第 {snapshot.get('version', 1)} 版"
    week_item, height = _wrapped_item(
        text=week_text,
        x=padding,
        y=y,
        width=content_width,
        font=meta_font,
        font_size=22,
        line_height=30,
        color=TEXT_MUTED,
        kind="meta",
    )
    items.append(week_item)
    y += height + 4

    published_raw = str(snapshot.get("published_at", ""))
    published_text = published_raw[:16].replace("T", " ") if len(published_raw) >= 16 else published_raw
    published_item, height = _wrapped_item(
        text=f"发布时间：{published_text}",
        x=padding,
        y=y,
        width=content_width,
        font=meta_font,
        font_size=22,
        line_height=30,
        color=TEXT_MUTED,
        kind="meta",
    )
    items.append(published_item)
    y += height + 22

    column_count = 3
    column_gap = 12
    chip_width = (content_width - column_gap * (column_count - 1)) // column_count
    text_inset = 12
    employee_text_width = chip_width - text_inset * 2

    for day in days:
        day_label = str(day.get("date", ""))
        day_item, height = _wrapped_item(
            text=day_label,
            x=padding + 16,
            y=y + 10,
            width=content_width - 32,
            font=day_font,
            font_size=28,
            line_height=38,
            color=TEXT_PRIMARY,
            kind="day",
        )
        boxes.append(
            BoxItem(
                x=padding,
                y=y,
                width=content_width,
                height=max(56, height + 20),
                fill=DAY_FILL,
                radius=14,
            )
        )
        items.append(day_item)
        y += max(56, height + 20) + 14

        shifts = day.get("shifts") or []
        if not shifts:
            empty_item, height = _wrapped_item(
                text="当天暂无排班",
                x=padding + 12,
                y=y,
                width=content_width - 24,
                font=empty_font,
                font_size=20,
                line_height=28,
                color=TEXT_MUTED,
                kind="empty",
            )
            items.append(empty_item)
            y += height + 20

        for shift in shifts:
            employees = shift.get("employees") or []
            shift_text = (
                f"{shift.get('name', '班次')}  "
                f"{shift.get('start_time', '')}–{shift.get('end_time', '')}"
                f" · {len(employees)} 人"
            )
            shift_item, height = _wrapped_item(
                text=shift_text,
                x=padding,
                y=y,
                width=content_width,
                font=shift_font,
                font_size=24,
                line_height=34,
                color=ACCENT,
                kind="shift",
            )
            items.append(shift_item)
            y += height + 10

            if not employees:
                empty_item, height = _wrapped_item(
                    text="暂无安排",
                    x=padding + text_inset,
                    y=y + 10,
                    width=employee_text_width,
                    font=empty_font,
                    font_size=20,
                    line_height=28,
                    color=TEXT_MUTED,
                    kind="empty",
                )
                boxes.append(
                    BoxItem(
                        x=padding,
                        y=y,
                        width=chip_width,
                        height=max(52, height + 20),
                        fill=CARD_FILL,
                        border=CARD_BORDER,
                        radius=12,
                    )
                )
                items.append(empty_item)
                y += max(52, height + 20) + 12
                continue

            for start_index in range(0, len(employees), column_count):
                row = employees[start_index : start_index + column_count]
                wrapped_cells = []
                for employee in row:
                    name = str(employee.get("display_name", "未命名"))
                    text_item, text_height = _wrapped_item(
                        text=name,
                        x=0,
                        y=0,
                        width=employee_text_width,
                        font=employee_font,
                        font_size=22,
                        line_height=30,
                        color=TEXT_PRIMARY,
                        kind="employee",
                    )
                    wrapped_cells.append((text_item.text, text_height))
                row_height = max(56, max(cell[1] + 20 for cell in wrapped_cells))

                for column, (text, text_height) in enumerate(wrapped_cells):
                    x = padding + column * (chip_width + column_gap)
                    boxes.append(
                        BoxItem(
                            x=x,
                            y=y,
                            width=chip_width,
                            height=row_height,
                            fill=CARD_FILL,
                            border=CARD_BORDER,
                            radius=12,
                        )
                    )
                    items.append(
                        TextItem(
                            text=text,
                            x=x + text_inset,
                            y=y + 10,
                            width=employee_text_width,
                            height=text_height,
                            font_size=22,
                            color=TEXT_PRIMARY,
                            kind="employee",
                        )
                    )
                y += row_height + 10
            y += 4
        y += 18

    height = max(720, y + padding - 24)
    return LayoutPlan(
        width=width,
        height=height,
        items=tuple(items),
        boxes=tuple(boxes),
    )


def render_schedule_png(
    snapshot: dict,
    font_path: Path | None = None,
) -> bytes:
    path = resolve_font_path(font_path)
    plan = layout_schedule(snapshot, path, width=1080)
    image = Image.new("RGB", (plan.width, plan.height), BACKGROUND)
    draw = ImageDraw.Draw(image)

    for box in plan.boxes:
        bounds = (
            box.x,
            box.y,
            box.x + box.width,
            box.y + box.height,
        )
        draw.rounded_rectangle(
            bounds,
            radius=box.radius,
            fill=box.fill,
            outline=box.border,
            width=1 if box.border else 0,
        )

    font_cache: dict[int, ImageFont.FreeTypeFont] = {}
    for item in plan.items:
        font = font_cache.get(item.font_size)
        if font is None:
            font = _font(path, item.font_size)
            font_cache[item.font_size] = font
        draw.multiline_text(
            (item.x, item.y),
            item.text,
            font=font,
            fill=item.color,
            spacing=4,
        )

    output = BytesIO()
    image.save(output, format="PNG", compress_level=6)
    return output.getvalue()
