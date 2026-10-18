# packages/api/app/reports/charts.py

"""Small vector drawings for the PDFs: metric charts, sparklines, status
badges and the chart legend.

Everything is black on white so it prints in greyscale: arms differ by line
style and marker shape, and post-session values use hollow markers.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from reportlab.graphics.shapes import (
    Circle,
    Drawing,
    Group,
    Line,
    PolyLine,
    Polygon,
    Rect,
    String,
)
from reportlab.lib import colors
from reportlab.pdfbase.pdfmetrics import stringWidth

from app.reports.catalogue import Metric
from app.reports.compute import (
    DECLINING,
    IMPROVING,
    PLATEAU,
    Note,
    Point,
    Status,
    line_segments,
)

FONT = "Helvetica"
INK = colors.HexColor("#111111")
GRID = colors.HexColor("#d4d4d4")
MUTED = colors.HexColor("#444444")
PAPER = colors.white

DASH = [3, 2]
MARKER_RADIUS = 2.2
SQUARE_SIZE = 4.2
TICK_FONT_SIZE = 7
DATE_TICKS = 4
VALUE_TICKS = 4

PLOT_LEFT = 28
PLOT_RIGHT = 10
PLOT_INSET = 5
PLOT_TOP = 13
PLOT_BOTTOM = 15


def short_date(day: date) -> str:
    return f"{day.day} {day:%b}"


def nice_ticks(low: float, high: float, whole_numbers: bool) -> list[float]:
    """Evenly spaced round values that cover `low` to `high`."""
    if high - low < 1e-9:
        low, high = low - 1, high + 1
    raw = (high - low) / VALUE_TICKS
    magnitude = 10 ** math.floor(math.log10(raw))
    step = next(m * magnitude for m in (1, 2, 2.5, 5, 10) if m * magnitude >= raw)
    if whole_numbers:
        step = max(1.0, round(step))
    start = math.floor(low / step) * step
    end = math.ceil(high / step) * step
    count = max(1, round((end - start) / step))
    return [start + index * step for index in range(count + 1)]


def tick_label(value: float, step: float) -> str:
    if abs(step - round(step)) < 1e-9:
        return f"{value:.0f}"
    if abs(step * 10 - round(step * 10)) < 1e-9:
        return f"{value:.1f}"
    return f"{value:.2f}"


def date_ticks(start: date, end: date) -> list[date]:
    days = (end - start).days
    if days <= 0:
        return [start]
    count = min(DATE_TICKS - 1, days)
    ticks = [start + timedelta(days=round(days * i / count)) for i in range(count + 1)]
    return sorted(set(ticks))


@dataclass(frozen=True)
class TimeAxis:
    start: date
    end: date
    left: float
    right: float

    def x(self, day: date) -> float:
        days = (self.end - self.start).days
        if days <= 0:
            return (self.left + self.right) / 2
        return self.left + (day - self.start).days / days * (self.right - self.left)


def _circle(x: float, y: float, filled: bool) -> Circle:
    return Circle(
        x,
        y,
        MARKER_RADIUS,
        fillColor=INK if filled else PAPER,
        strokeColor=INK,
        strokeWidth=0.8,
    )


def _square(x: float, y: float, filled: bool) -> Rect:
    half = SQUARE_SIZE / 2
    return Rect(
        x - half,
        y - half,
        SQUARE_SIZE,
        SQUARE_SIZE,
        fillColor=INK if filled else PAPER,
        strokeColor=INK,
        strokeWidth=0.8,
    )


def _polyline(coords: Sequence[tuple[float, float]], dashed: bool, width: float) -> PolyLine:
    flat = [value for pair in coords for value in pair]
    return PolyLine(
        flat,
        strokeColor=INK,
        strokeWidth=width,
        strokeDashArray=DASH if dashed else None,
        fillColor=None,
    )


def _note_marker(x: float, y: float, label: str) -> Group:
    width = 4 + stringWidth(label, FONT, 5.5)
    return Group(
        Rect(x - width / 2, y, width, 7, fillColor=PAPER, strokeColor=INK, strokeWidth=0.5),
        String(x, y + 1.7, label, fontName=FONT, fontSize=5.5, textAnchor="middle", fillColor=INK),
    )


def metric_chart(
    *,
    width: float,
    height: float,
    start: date,
    end: date,
    metric: Metric,
    affected: Sequence[Point],
    unaffected: Sequence[Point],
    post: Sequence[Point],
    unaffected_post: Sequence[Point],
    notes: Sequence[Note],
) -> Drawing:
    """One metric over time on a proportional date axis."""
    drawing = Drawing(width, height)
    bottom = PLOT_BOTTOM
    top = height - PLOT_TOP
    axis = TimeAxis(start, end, PLOT_LEFT + PLOT_INSET, width - PLOT_RIGHT - PLOT_INSET)
    plot_left = PLOT_LEFT
    plot_right = width - PLOT_RIGHT

    values = [p.value for p in [*affected, *unaffected, *post, *unaffected_post]]
    if not values:
        drawing.add(
            String(width / 2, height / 2, "No data", fontName=FONT, fontSize=8,
                   textAnchor="middle", fillColor=MUTED)
        )
        return drawing

    ticks = nice_ticks(min(values), max(values), metric.decimals == 0)
    step = ticks[1] - ticks[0] if len(ticks) > 1 else 1.0
    low, high = ticks[0], ticks[-1]

    def y(value: float) -> float:
        return bottom + (value - low) / (high - low) * (top - bottom)

    for tick in ticks:
        drawing.add(Line(plot_left, y(tick), plot_right, y(tick), strokeColor=GRID, strokeWidth=0.4))
        drawing.add(
            String(plot_left - 2, y(tick) - 2.4, tick_label(tick, step), fontName=FONT,
                   fontSize=TICK_FONT_SIZE, textAnchor="end", fillColor=INK)
        )

    date_marks = date_ticks(start, end)
    for index, day in enumerate(date_marks):
        x = axis.x(day)
        label_x = x
        anchor = "middle"
        if len(date_marks) > 1 and index == 0:
            anchor, label_x = "start", plot_left
        elif len(date_marks) > 1 and index == len(date_marks) - 1:
            anchor, label_x = "end", plot_right
        drawing.add(Line(x, bottom, x, bottom - 2, strokeColor=INK, strokeWidth=0.5))
        drawing.add(
            String(label_x, bottom - 9, short_date(day), fontName=FONT, fontSize=TICK_FONT_SIZE,
                   textAnchor=anchor, fillColor=INK)
        )

    drawing.add(Line(plot_left, bottom, plot_right, bottom, strokeColor=INK, strokeWidth=0.6))
    drawing.add(Line(plot_left, bottom, plot_left, top, strokeColor=INK, strokeWidth=0.6))

    unit_label = Group(
        String(0, 0, metric.unit, fontName=FONT, fontSize=6.5, textAnchor="middle", fillColor=INK)
    )
    unit_label.transform = (0, 1, -1, 0, 6, (bottom + top) / 2)
    drawing.add(unit_label)

    def coords(points: Sequence[Point]) -> list[tuple[float, float]]:
        return [(axis.x(p.visit.date), y(p.value)) for p in points]

    for segment in line_segments(unaffected):
        if len(segment) > 1:
            drawing.add(_polyline(coords(segment), dashed=True, width=0.9))
    for x, value_y in coords(unaffected):
        drawing.add(_square(x, value_y, filled=True))

    for segment in line_segments(affected):
        if len(segment) > 1:
            drawing.add(_polyline(coords(segment), dashed=False, width=1.1))
    for x, value_y in coords(affected):
        drawing.add(_circle(x, value_y, filled=True))

    for x, value_y in coords(unaffected_post):
        drawing.add(_square(x, value_y, filled=False))
    for x, value_y in coords(post):
        drawing.add(_circle(x, value_y, filled=False))

    numbers_by_date: dict[date, list[int]] = {}
    for note in notes:
        numbers_by_date.setdefault(note.date, []).append(note.number)
    for day, numbers in numbers_by_date.items():
        label = str(numbers[0]) if len(numbers) == 1 else f"{min(numbers)}-{max(numbers)}"
        drawing.add(_note_marker(axis.x(day), height - 9, label))

    return drawing


def sparkline(
    points: Sequence[Point], start: date, end: date, width: float, height: float
) -> Drawing | None:
    """A tiny trend line of per-visit values, or None with fewer than two."""
    if len(points) < 2:
        return None
    drawing = Drawing(width, height)
    axis = TimeAxis(start, end, 2, width - 3)
    values = [p.value for p in points]
    low, high = min(values), max(values)

    def y(value: float) -> float:
        if high - low < 1e-9:
            return height / 2
        return 2 + (value - low) / (high - low) * (height - 4)

    for segment in line_segments(points):
        if len(segment) > 1:
            drawing.add(
                _polyline([(axis.x(p.visit.date), y(p.value)) for p in segment], False, 0.9)
            )
    last = points[-1]
    drawing.add(Circle(axis.x(last.visit.date), y(last.value), 1.5, fillColor=INK, strokeColor=INK))
    return drawing


def status_icon(status: Status, x: float, y: float) -> Group:
    """A shape per status that stays distinct in greyscale."""
    if status == IMPROVING:
        return Group(Polygon([x, y, x + 7, y, x + 3.5, y + 7], fillColor=INK, strokeColor=INK, strokeWidth=0.5))
    if status == DECLINING:
        return Group(Polygon([x, y + 7, x + 7, y + 7, x + 3.5, y], fillColor=PAPER, strokeColor=INK, strokeWidth=0.9))
    if status == PLATEAU:
        return Group(Rect(x, y + 2.2, 7, 2.6, fillColor=INK, strokeColor=INK, strokeWidth=0.5))
    return Group(
        Circle(x + 3.5, y + 3.5, 3, fillColor=PAPER, strokeColor=INK, strokeWidth=0.8, strokeDashArray=[1.4, 1])
    )


def status_badge(status: Status, width: float, font_size: float) -> Drawing:
    drawing = Drawing(width, 9)
    drawing.add(status_icon(status, 0, 1))
    drawing.add(String(10, 1.8, status, fontName=FONT, fontSize=font_size, fillColor=INK))
    return drawing


@dataclass(frozen=True)
class LegendOptions:
    affected_label: str
    unaffected_label: str | None
    show_post: bool
    show_notes: bool


def legend(options: LegendOptions, width: float, font_size: float) -> Drawing:
    drawing = Drawing(width, 10)
    x = 0.0
    baseline = 2.0
    middle = 4.5

    def label(text: str) -> None:
        nonlocal x
        drawing.add(String(x, baseline, text, fontName=FONT, fontSize=font_size, fillColor=INK))
        x += stringWidth(text, FONT, font_size) + 12

    drawing.add(Line(x, middle, x + 20, middle, strokeColor=INK, strokeWidth=1.1))
    drawing.add(_circle(x + 10, middle, filled=True))
    x += 24
    label(options.affected_label)

    if options.unaffected_label is not None:
        drawing.add(Line(x, middle, x + 20, middle, strokeColor=INK, strokeWidth=0.9, strokeDashArray=DASH))
        drawing.add(_square(x + 10, middle, filled=True))
        x += 24
        label(options.unaffected_label)

    if options.show_post:
        drawing.add(_circle(x + 3, middle, filled=False))
        x += 4
        if options.unaffected_label is not None:
            drawing.add(_square(x + 6, middle, filled=False))
            x += 6
        x += 6
        label("Post-session value (not used for status)")

    if options.show_notes:
        drawing.add(_note_marker(x + 4, middle - 3.5, "1"))
        x += 11
        label("Trial note")

    return drawing
