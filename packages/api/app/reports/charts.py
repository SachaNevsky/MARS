# packages/api/app/reports/charts.py

"""Small vector drawings for the PDFs: metric charts, sparklines, status
badges and the chart legend.

Everything is black on white so it prints in greyscale: the affected arm has
a solid line and circles, the unaffected arm a dashed line and squares.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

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
    Point,
    Status,
    line_segments,
)

FONT = "Helvetica"
FONT_BOLD = "Helvetica-Bold"
INK = colors.HexColor("#111111")
GRID = colors.HexColor("#d4d4d4")
MUTED = colors.HexColor("#444444")
PAPER = colors.white

DASH = [3, 2]
MARKER_RADIUS = 2.1
MIN_MARKER_RADIUS = 0.9
MARKER_SPACING = 2.6
TICK_FONT_SIZE = 7
VALUE_TICKS = 4
DATE_LABEL_GAP = 3
ROTATION = 0.7071
ROTATED_LABEL_SPACING = 9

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


def _circle(x: float, y: float, radius: float = MARKER_RADIUS) -> Circle:
    return Circle(x, y, radius, fillColor=INK, strokeColor=INK, strokeWidth=0.6)


def _square(x: float, y: float, radius: float = MARKER_RADIUS) -> Rect:
    side = radius * 1.8
    return Rect(
        x - side / 2, y - side / 2, side, side,
        fillColor=INK, strokeColor=INK, strokeWidth=0.6,
    )


def _polyline(
    coords: Sequence[tuple[float, float]],
    dashed: bool,
    width: float,
) -> PolyLine:
    flat = [value for pair in coords for value in pair]
    return PolyLine(
        flat,
        strokeColor=INK,
        strokeWidth=width,
        strokeDashArray=DASH if dashed else None,
        fillColor=None,
    )


def _spaced(xs: Sequence[float], spacing: float) -> list[int]:
    """Indexes of the positions to label, at least `spacing` apart.

    The first and last positions are always kept; the ones in between are
    dropped as needed so no two labels overlap.
    """
    if not xs:
        return []
    kept = [0]
    for index in range(1, len(xs)):
        if xs[index] - xs[kept[-1]] >= spacing:
            kept.append(index)
    last = len(xs) - 1
    if kept[-1] != last:
        while len(kept) > 1 and xs[last] - xs[kept[-1]] < spacing:
            kept.pop()
        kept.append(last)
    return kept


def _marker_radius(xs: Sequence[float]) -> float:
    """Smaller markers when visits are close together on the axis."""
    gaps = [b - a for a, b in zip(xs, xs[1:]) if b - a > 0]
    if not gaps:
        return MARKER_RADIUS
    return max(MIN_MARKER_RADIUS, min(MARKER_RADIUS, min(gaps) / MARKER_SPACING))


def metric_chart(
    *,
    width: float,
    height: float,
    start: date,
    end: date,
    metric: Metric,
    affected: Sequence[Point],
    unaffected: Sequence[Point],
) -> Drawing:
    """One metric over time on a proportional date axis.

    Every date with a value gets a tick. Labels sit flat when they all fit,
    otherwise they are turned 45 degrees, and if there are still too many
    some are left out so none overlap.
    """
    drawing = Drawing(width, height)
    axis = TimeAxis(start, end, PLOT_LEFT + PLOT_INSET, width - PLOT_RIGHT - PLOT_INSET)
    plot_left = PLOT_LEFT
    plot_right = width - PLOT_RIGHT

    points = [*affected, *unaffected]
    if not points:
        drawing.add(
            String(width / 2, height / 2, "No data", fontName=FONT, fontSize=8,
                   textAnchor="middle", fillColor=MUTED)
        )
        return drawing

    days = sorted({p.visit.date for p in points})
    labels = [short_date(day) for day in days]
    label_width = max(stringWidth(label, FONT, TICK_FONT_SIZE) for label in labels)
    xs = [axis.x(day) for day in days]
    flat = len(_spaced(xs, label_width + DATE_LABEL_GAP)) == len(xs)
    labelled = set(range(len(xs))) if flat else set(_spaced(xs, ROTATED_LABEL_SPACING))
    bottom = PLOT_BOTTOM if flat else 6 + label_width * ROTATION + 4
    top = height - PLOT_TOP
    radius = _marker_radius(xs)

    values = [p.value for p in points]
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

    for index, (x, label) in enumerate(zip(xs, labels)):
        drawing.add(Line(x, bottom, x, bottom - 2, strokeColor=INK, strokeWidth=0.5))
        if index not in labelled:
            continue
        if not flat:
            turned = Group(
                String(0, 0, label, fontName=FONT, fontSize=TICK_FONT_SIZE,
                       textAnchor="end", fillColor=INK)
            )
            turned.transform = (ROTATION, ROTATION, -ROTATION, ROTATION, x + 2, bottom - 5)
            drawing.add(turned)
            continue
        half = stringWidth(label, FONT, TICK_FONT_SIZE) / 2
        label_x = min(max(x, half), width - half)
        drawing.add(
            String(label_x, bottom - 9, label, fontName=FONT, fontSize=TICK_FONT_SIZE,
                   textAnchor="middle", fillColor=INK)
        )

    drawing.add(Line(plot_left, bottom, plot_right, bottom, strokeColor=INK, strokeWidth=0.6))
    drawing.add(Line(plot_left, bottom, plot_left, top, strokeColor=INK, strokeWidth=0.6))

    unit_label = Group(
        String(0, 0, metric.unit, fontName=FONT, fontSize=6.5, textAnchor="middle", fillColor=INK)
    )
    unit_label.transform = (0, 1, -1, 0, 6, (bottom + top) / 2)
    drawing.add(unit_label)

    def coords(series: Sequence[Point]) -> list[tuple[float, float]]:
        return [(axis.x(p.visit.date), y(p.value)) for p in series]

    for segment in line_segments(unaffected):
        if len(segment) > 1:
            drawing.add(_polyline(coords(segment), dashed=True, width=0.9))
    for x, value_y in coords(unaffected):
        drawing.add(_square(x, value_y, radius))

    for segment in line_segments(affected):
        if len(segment) > 1:
            drawing.add(_polyline(coords(segment), dashed=False, width=1.1))
    for x, value_y in coords(affected):
        drawing.add(_circle(x, value_y, radius))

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


def headline_drawing(
    label: str, parts: Sequence[tuple[Status, str]], width: float, font_size: float
) -> Drawing:
    """A headline line: bold label, then each status icon with its text."""
    title = f"{label}:"
    gap = 10.0
    needed = stringWidth(title, FONT_BOLD, font_size) + sum(
        10 + stringWidth(part, FONT, font_size) + gap for _, part in parts
    )
    size = font_size * min(1.0, width / needed) if needed > 0 else font_size
    drawing = Drawing(width, size + 4)
    baseline = 2.5
    drawing.add(String(0, baseline, title, fontName=FONT_BOLD, fontSize=size, fillColor=INK))
    x = stringWidth(title, FONT_BOLD, size) + 6
    for status, part in parts:
        drawing.add(status_icon(status, x, baseline - 0.5))
        x += 10
        drawing.add(String(x, baseline, part, fontName=FONT, fontSize=size, fillColor=INK))
        x += stringWidth(part, FONT, size) + gap
    return drawing


def status_badge(status: Status, width: float, font_size: float) -> Drawing:
    drawing = Drawing(width, 9)
    drawing.add(status_icon(status, 0, 1))
    drawing.add(String(10, 1.8, status, fontName=FONT, fontSize=font_size, fillColor=INK))
    return drawing


@dataclass(frozen=True)
class LegendOptions:
    affected_label: str
    unaffected_label: str | None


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
    drawing.add(_circle(x + 10, middle))
    x += 24
    label(options.affected_label)

    if options.unaffected_label is not None:
        drawing.add(
            Line(x, middle, x + 20, middle, strokeColor=INK, strokeWidth=0.9, strokeDashArray=DASH)
        )
        drawing.add(_square(x + 10, middle))
        x += 24
        label(options.unaffected_label)

    return drawing
