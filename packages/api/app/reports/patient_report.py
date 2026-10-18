# packages/api/app/reports/patient_report.py

"""ReportLab layouts for the two export PDFs.

`build_session_summary` renders the Objective section of a SOAP note for one
visit. `build_patient_summary` renders the handover and progress summaries.
Both take values already worked out in `app.reports.compute`.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from io import BytesIO
from typing import Literal
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    Flowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.reports.catalogue import (
    ACTIVE_MOVEMENT_ONLY,
    DEFINITIONS_ARE_PLACEHOLDERS,
    FUNCTIONAL_METRICS,
    RECORDING_PROTOCOL,
    RECORDING_PROTOCOL_IS_PLACEHOLDER,
    THRESHOLDS_ARE_PLACEHOLDERS,
    Metric,
)
from app.reports.charts import (
    LegendOptions,
    legend,
    metric_chart,
    short_date,
    sparkline,
    status_badge,
)
from app.reports.compute import (
    ActionSummary,
    arm_phrase,
    MetricSummary,
    Note,
    PatientSummary,
    SessionGroup,
    SessionRow,
    SessionTables,
    Side,
    TrendValue,
    arm_label,
    other_side,
)

PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN = 15 * mm
BOTTOM_MARGIN = 18 * mm
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN
FONT = "Helvetica"
FONT_BOLD = "Helvetica-Bold"
FONT_ITALIC = "Helvetica-Oblique"

INK = colors.HexColor("#111111")
MUTED = colors.HexColor("#444444")
RULE = colors.HexColor("#999999")
LIGHT_RULE = colors.HexColor("#bbbbbb")
GROUP_FILL = colors.HexColor("#eeeeee")
CHANGE_FILL = colors.HexColor("#e2e2e2")

BODY = ParagraphStyle("Body", fontName=FONT, fontSize=9, leading=11.5, textColor=INK)
SMALL = ParagraphStyle("Small", parent=BODY, fontSize=8, leading=10, textColor=MUTED)
TITLE = ParagraphStyle(
    "Title", parent=BODY, fontName=FONT_BOLD, fontSize=13, leading=16, spaceAfter=3 * mm
)
HEADING = ParagraphStyle(
    "Heading", parent=BODY, fontName=FONT_BOLD, fontSize=11, leading=14,
    spaceBefore=4 * mm, spaceAfter=1.5 * mm,
)
SUBHEADING = ParagraphStyle(
    "Subheading", parent=BODY, fontName=FONT_BOLD, fontSize=10, leading=12.5,
    spaceBefore=3 * mm, spaceAfter=1 * mm,
)
CELL = ParagraphStyle("Cell", parent=BODY, fontSize=9, leading=11)
CELL_RIGHT = ParagraphStyle("CellRight", parent=CELL, alignment=TA_RIGHT)
CELL_BOLD = ParagraphStyle("CellBold", parent=CELL, fontName=FONT_BOLD)
CELL_ITALIC = ParagraphStyle("CellItalic", parent=CELL, fontName=FONT_ITALIC)
HEAD = ParagraphStyle("Head", parent=BODY, fontName=FONT_BOLD, fontSize=8, leading=9.5)
HEAD_RIGHT = ParagraphStyle("HeadRight", parent=HEAD, alignment=TA_RIGHT)
HEAD_NARROW = ParagraphStyle("HeadNarrow", parent=HEAD_RIGHT, fontSize=7, leading=8.5)
FIELD_KEY = ParagraphStyle("FieldKey", parent=BODY, fontSize=7.5, leading=9, textColor=MUTED)
FIELD_VALUE = ParagraphStyle("FieldValue", parent=BODY, fontSize=9.5, leading=12)
PATIENT_NAME = ParagraphStyle(
    "PatientName", parent=BODY, fontName=FONT_BOLD, fontSize=13, leading=16
)
BOX_LABEL = ParagraphStyle(
    "BoxLabel", parent=BODY, fontName=FONT_BOLD, fontSize=8, leading=10, spaceAfter=1 * mm
)
CHART_TITLE = ParagraphStyle(
    "ChartTitle", parent=BODY, fontName=FONT_BOLD, fontSize=8, leading=10
)
NOTE = ParagraphStyle("Note", parent=BODY, fontSize=8.5, leading=10.5)

CHART_COLUMNS = 3
CHART_CELL_WIDTH = CONTENT_WIDTH / CHART_COLUMNS
CHART_PADDING = 1.5 * mm
CHART_WIDTH = CHART_CELL_WIDTH - 2 * CHART_PADDING
CHART_HEIGHT = 36 * mm
SPARK_WIDTH = 15 * mm
SPARK_HEIGHT = 4.5 * mm

NOTES_IN_PANEL_MAX = 6
COMMENT_MAX_LINES = 20

PHASE_LABEL: dict[str | None, str] = {"pre": "Pre", "post": "Post", None: "-"}
METHOD_LINE = "Measured from video using pose estimation; active movement only."
DASH = "-"

Audience = Literal["Handover", "Progress"]


@dataclass(frozen=True)
class ReportContext:
    patient_name: str
    participant_code: str
    date_of_birth: date
    affected_side: Side
    dominant_hand: Side | None
    scope_label: str
    scope_value: str
    clinicians: list[str]
    generated_by: str
    generated_at: datetime


@dataclass(frozen=True)
class SummaryOptions:
    audience: Audience
    trend_value: TrendValue
    start: date
    end: date
    include_overview: bool
    include_charts: bool
    include_method: bool
    include_best: bool
    include_percent: bool
    include_unaffected: bool
    show_post: bool
    include_notes: bool
    summary_text: str


def format_short_date(value: date) -> str:
    """Format a date as e.g. "5 Oct 2026"."""
    return f"{value.day} {value:%b %Y}"


def format_datetime(value: datetime) -> str:
    """Format a timezone-aware datetime as e.g. "5 October 2026, 14:32 (BST)"."""
    return f"{value.day} {value:%B %Y, %H:%M} ({value.tzname()})"


def format_value(value: float | None, metric: Metric) -> str:
    if value is None:
        return DASH
    return f"{value:.{metric.decimals}f}"


def format_change(value: float | None, metric: Metric) -> str:
    if value is None:
        return DASH
    text = f"{value:+.{metric.decimals}f}"
    if float(text) == 0:
        return f"{0:.{metric.decimals}f}"
    return text


def format_percent(value: float | None) -> str:
    return DASH if value is None else f"{value:.0f}%"


def side_name(side: Side) -> str:
    return "Left" if side == "left" else "Right"


def text(value: str, style: ParagraphStyle) -> Paragraph:
    """A paragraph of user or label text, escaped, keeping line breaks."""
    return Paragraph(escape(value).replace("\n", "<br/>"), style)


def markup(value: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(value, style)


def numbered_canvas(context: ReportContext) -> type[Canvas]:
    """A canvas class that draws the footer with "Page X of Y" on every page."""
    left = f"{context.patient_name} | Participant {context.participant_code}"
    right = f"Generated {format_datetime(context.generated_at)}"

    class FooterCanvas(Canvas):
        def __init__(self, *args: object, **kwargs: object) -> None:
            super().__init__(*args, **kwargs)
            self._pages: list[dict[str, object]] = []

        def showPage(self) -> None:
            self._pages.append(dict(self.__dict__))
            self._startPage()

        def save(self) -> None:
            total = len(self._pages)
            for number, state in enumerate(self._pages, start=1):
                self.__dict__.update(state)
                self._draw_footer(number, total)
                super().showPage()
            super().save()

        def _draw_footer(self, number: int, total: int) -> None:
            y = 9 * mm
            self.setStrokeColor(RULE)
            self.setLineWidth(0.5)
            self.line(MARGIN, y + 3.5 * mm, PAGE_WIDTH - MARGIN, y + 3.5 * mm)
            self.setFont(FONT, 8)
            self.setFillColor(MUTED)
            self.drawString(MARGIN, y, left)
            self.drawCentredString(PAGE_WIDTH / 2, y, f"Page {number} of {total}")
            self.drawRightString(PAGE_WIDTH - MARGIN, y, right)

    return FooterCanvas


def render(story: list[Flowable], context: ReportContext, title: str) -> bytes:
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=BOTTOM_MARGIN,
        title=f"{title} - {context.participant_code}",
        author="MARS",
    )
    document.build(story, canvasmaker=numbered_canvas(context))
    return buffer.getvalue()


def header_block(context: ReportContext) -> Table:
    identity = [
        text(context.patient_name, PATIENT_NAME),
        text(
            f"Participant {context.participant_code} | "
            f"DOB {format_short_date(context.date_of_birth)}",
            FIELD_VALUE,
        ),
    ]
    sides = [
        text("AFFECTED SIDE", FIELD_KEY),
        text(side_name(context.affected_side), FIELD_VALUE),
    ]
    if context.dominant_hand is not None:
        sides += [
            text("DOMINANT HAND", FIELD_KEY),
            text(side_name(context.dominant_hand), FIELD_VALUE),
        ]
    scope = [
        text(context.scope_label.upper(), FIELD_KEY),
        text(context.scope_value, FIELD_VALUE),
        text("ASSESSING CLINICIAN(S)", FIELD_KEY),
        text(", ".join(context.clinicians) or DASH, FIELD_VALUE),
    ]
    generated = text(
        f"Generated by {context.generated_by} on "
        f"{format_datetime(context.generated_at)}",
        SMALL,
    )
    table = Table(
        [[identity, sides, scope], [generated, "", ""]],
        colWidths=[CONTENT_WIDTH * 0.4, CONTENT_WIDTH * 0.25, CONTENT_WIDTH * 0.35],
    )
    table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.75, INK),
                ("SPAN", (0, 1), (-1, 1)),
                ("LINEABOVE", (0, 1), (-1, 1), 0.5, RULE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3 * mm),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2 * mm),
                ("TOPPADDING", (0, 0), (-1, 0), 2.5 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 2 * mm),
                ("TOPPADDING", (0, 1), (-1, 1), 1.2 * mm),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 1.5 * mm),
            ]
        )
    )
    return table


def tidy_comment(body: str) -> str:
    """Drop blank lines and fold very long comments so the box fits on a page."""
    lines = [line.strip() for line in body.strip().splitlines() if line.strip()]
    if len(lines) > COMMENT_MAX_LINES:
        lines = lines[: COMMENT_MAX_LINES - 1] + [" ".join(lines[COMMENT_MAX_LINES - 1:])]
    return "\n".join(lines)


def comment_box(label: str, body: str) -> Table:
    """A comment kept visibly apart from measured values."""
    table = Table(
        [[[text(label, BOX_LABEL), text(tidy_comment(body), BODY)]]],
        colWidths=[CONTENT_WIDTH],
    )
    table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.75, INK),
                ("LINEBEFORE", (0, 0), (0, 0), 3, INK),
                ("LEFTPADDING", (0, 0), (-1, -1), 3 * mm),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3 * mm),
                ("TOPPADDING", (0, 0), (-1, -1), 2 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5 * mm),
            ]
        )
    )
    return table


def comment_label(kind: str, context: ReportContext) -> str:
    return (
        f"{kind} - {context.generated_by}, "
        f"{format_short_date(context.generated_at.date())}"
    )


def base_table_style(header_rows: int) -> list[tuple[object, ...]]:
    return [
        ("FONT", (0, 0), (-1, -1), FONT, 9),
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("VALIGN", (0, 0), (-1, header_rows - 1), "BOTTOM"),
        ("VALIGN", (0, header_rows), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 1.2 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 1.2 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 0.9 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.1 * mm),
        ("LINEBELOW", (0, header_rows - 1), (-1, header_rows - 1), 1, INK),
        ("LINEBELOW", (0, header_rows), (-1, -1), 0.5, RULE),
    ]


def group_style(row: int) -> list[tuple[object, ...]]:
    return [
        ("SPAN", (0, row), (-1, row)),
        ("BACKGROUND", (0, row), (-1, row), GROUP_FILL),
        ("LINEBELOW", (0, row), (-1, row), 0.5, INK),
    ]


def change_style(row: int) -> list[tuple[object, ...]]:
    return [
        ("BACKGROUND", (0, row), (-1, row), CHANGE_FILL),
        ("FONT", (0, row), (-1, row), FONT_ITALIC, 9),
    ]


def note_list(notes: Sequence[Note], with_year: bool) -> list[Flowable]:
    formatter = format_short_date if with_year else short_date
    return [
        text(f"[{note.number}] {formatter(note.date)} - {note.text}", NOTE)
        for note in notes
    ]


def _trial_cells(row: SessionRow, affected_side: Side) -> list[object]:
    trial = row.trial
    assert trial is not None
    return [
        str(row.number),
        f"{trial.recorded_at:%H:%M}",
        arm_label(row.side, affected_side),
    ]


def _change_label(row: SessionRow, affected_side: Side) -> Paragraph:
    marker = f"<super>{row.footnote}</super>" if row.footnote else ""
    arm = escape(arm_label(row.side, affected_side))
    return markup(f"Change (post - pre){marker}<br/>{arm}", CELL_ITALIC)


SESSION_LEADING = [9 * mm, 10.5 * mm, 22 * mm]
SESSION_TRAILING = [10 * mm, 10 * mm]
NARROW_PADDING = 0.8 * mm
PRE_POST_HEADER = "Pre/<br/>Post"


def session_functional_table(
    groups: Sequence[SessionGroup], affected_side: Side, include_percent: bool
) -> Table:
    used = {m.key for group in groups for m in group.metrics}
    metrics = [m for m in FUNCTIONAL_METRICS if m.key in used]
    columns: list[tuple[Metric, bool]] = []
    for metric in metrics:
        columns.append((metric, False))
        if include_percent and metric.percent_of_unaffected:
            columns.append((metric, True))

    fixed = SESSION_LEADING
    trailing = SESSION_TRAILING
    available = CONTENT_WIDTH - sum(fixed) - sum(trailing)
    metric_width = min(available / max(len(columns), 1), 22 * mm)
    widths = fixed + [metric_width] * len(columns) + trailing
    first_metric = len(fixed)
    phase_column = first_metric + len(columns)

    top: list[object] = [text("Trial", HEAD_RIGHT), text("Time", HEAD), text("Arm", HEAD)]
    sub: list[object] = ["", "", ""]
    spans: list[tuple[object, ...]] = [
        ("SPAN", (0, 0), (0, 1)),
        ("SPAN", (1, 0), (1, 1)),
        ("SPAN", (2, 0), (2, 1)),
        ("SPAN", (phase_column, 0), (phase_column, 1)),
        ("SPAN", (phase_column + 1, 0), (phase_column + 1, 1)),
    ]
    for index, (metric, is_percent) in enumerate(columns):
        column = first_metric + index
        if is_percent:
            top.append("")
            sub.append(text("% unaff.", HEAD_NARROW))
            spans.append(("SPAN", (column - 1, 0), (column, 0)))
        else:
            top.append(text(metric.short_label, HEAD_NARROW))
            sub.append(text(metric.unit, HEAD_NARROW))
    top += [markup(PRE_POST_HEADER, HEAD), text("Notes", HEAD)]
    sub += ["", ""]

    data: list[list[object]] = [top, sub]
    style = base_table_style(2) + spans
    style += [
        ("LEFTPADDING", (0, 0), (-1, -1), NARROW_PADDING),
        ("RIGHTPADDING", (0, 0), (-1, -1), NARROW_PADDING),
    ]
    style.append(("ALIGN", (0, 2), (0, -1), "RIGHT"))
    style.append(("ALIGN", (first_metric, 2), (phase_column - 1, -1), "RIGHT"))

    for group in groups:
        group_keys = {m.key for m in group.metrics}
        style += group_style(len(data))
        data.append([text(group.action.name, CELL_BOLD)] + [""] * (len(widths) - 1))
        for row in group.rows:
            cells: list[object]
            if row.is_change:
                style += change_style(len(data))
                style.append(("SPAN", (0, len(data)), (2, len(data))))
                cells = [_change_label(row, affected_side), "", ""]
            else:
                cells = _trial_cells(row, affected_side)
            for metric, is_percent in columns:
                if metric.key not in group_keys:
                    cells.append("")
                elif row.is_change:
                    cells.append("" if is_percent else format_change(row.values.get(metric.key), metric))
                elif is_percent:
                    cells.append(format_percent(row.percents.get(metric.key)) if row.affected else DASH)
                else:
                    cells.append(format_value(row.values.get(metric.key), metric))
            if row.is_change or row.trial is None:
                cells += ["", ""]
            else:
                cells += [
                    PHASE_LABEL[row.trial.phase],
                    f"[{row.note}]" if row.note is not None else "",
                ]
            data.append(cells)

    table = Table(data, colWidths=widths, repeatRows=2, hAlign="LEFT")
    table.setStyle(TableStyle(style))
    return table


def session_rom_table(
    groups: Sequence[SessionGroup], affected_side: Side, include_percent: bool
) -> Table:
    unit = groups[0].metrics[0].unit
    show_percent = include_percent and any(g.metrics[0].percent_of_unaffected for g in groups)
    widths = [*SESSION_LEADING, 24 * mm]
    headers: list[object] = [
        text("Trial", HEAD_RIGHT),
        text("Time", HEAD),
        text("Arm", HEAD),
        text(f"Value ({unit})", HEAD_RIGHT),
    ]
    if show_percent:
        widths.append(16 * mm)
        headers.append(text("% unaff.", HEAD_RIGHT))
    widths += SESSION_TRAILING
    headers += [markup(PRE_POST_HEADER, HEAD), text("Notes", HEAD)]

    data: list[list[object]] = [headers]
    style = base_table_style(1) + [
        ("LEFTPADDING", (0, 0), (-1, -1), NARROW_PADDING),
        ("RIGHTPADDING", (0, 0), (-1, -1), NARROW_PADDING),
    ]
    style.append(("ALIGN", (0, 1), (0, -1), "RIGHT"))
    style.append(("ALIGN", (3, 1), (4 if show_percent else 3, -1), "RIGHT"))

    for group in groups:
        metric = group.metrics[0]
        style += group_style(len(data))
        data.append(
            [text(f"{group.action.name} - {metric.label.lower()} ({metric.unit})", CELL_BOLD)]
            + [""] * (len(widths) - 1)
        )
        for row in group.rows:
            cells: list[object]
            if row.is_change:
                style += change_style(len(data))
                style.append(("SPAN", (0, len(data)), (2, len(data))))
                cells = [
                    _change_label(row, affected_side),
                    "",
                    "",
                    format_change(row.values.get(metric.key), metric),
                ]
                if show_percent:
                    cells.append("")
                cells += ["", ""]
            else:
                assert row.trial is not None
                cells = _trial_cells(row, affected_side) + [
                    format_value(row.values.get(metric.key), metric)
                ]
                if show_percent:
                    cells.append(
                        format_percent(row.percents.get(metric.key)) if row.affected else DASH
                    )
                cells += [
                    PHASE_LABEL[row.trial.phase],
                    f"[{row.note}]" if row.note is not None else "",
                ]
            data.append(cells)

    table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle(style))
    return table


def build_session_summary(
    context: ReportContext,
    tables: SessionTables,
    *,
    observations: str,
    include_percent: bool,
) -> bytes:
    story: list[Flowable] = [
        header_block(context),
        Spacer(1, 4 * mm),
        text("Objective - upper limb movement assessment (video-based)", TITLE),
    ]
    if tables.functional:
        story += [
            text("Functional tasks", HEADING),
            session_functional_table(tables.functional, context.affected_side, include_percent),
        ]
    if tables.rom:
        story += [
            text("Range of motion", HEADING),
            session_rom_table(tables.rom, context.affected_side, include_percent),
        ]
    if tables.footnotes:
        story.append(Spacer(1, 1.5 * mm))
        story += [text(f"{f.marker}. {f.text}", SMALL) for f in tables.footnotes]
    if tables.notes:
        story.append(text("Trial notes", SUBHEADING))
        story += note_list(tables.notes, with_year=True)
    if observations.strip():
        story += [
            Spacer(1, 3 * mm),
            comment_box(
                comment_label("Additional objective observations", context),
                observations.strip(),
            ),
        ]
    story += [Spacer(1, 3 * mm), text(METHOD_LINE, SMALL)]
    return render(story, context, "Session summary")


def value_with_date(value: str, day: date | None) -> Paragraph:
    if day is None:
        return text(value, CELL_RIGHT)
    return markup(
        f"{escape(value)}<br/><font size=7 color='#444444'>{short_date(day)}</font>",
        CELL_RIGHT,
    )


def metric_title(metric: Metric) -> str:
    return f"{metric.label} ({metric.unit})"


def percent_pair(summary: MetricSummary) -> str:
    if not summary.metric.percent_of_unaffected:
        return DASH
    if not summary.has_trend:
        return format_percent(summary.percent_baseline)
    return (
        f"{format_percent(summary.percent_baseline)} -> "
        f"{format_percent(summary.percent_latest)}"
    )


def overview_groups(summary: PatientSummary) -> list[tuple[str, list[MetricSummary]]]:
    groups: list[tuple[str, list[MetricSummary]]] = []
    rom: list[MetricSummary] = []
    for action in summary.actions:
        if action.action.category == "rom":
            rom += action.metrics
            continue
        visits = action.trend_visit_count
        label = f"{action.action.name} ({visits} visit{'' if visits == 1 else 's'})"
        groups.append((label, action.metrics))
    if rom:
        groups.append(("Range of motion", rom))
    return groups


def overview_table(summary: PatientSummary, options: SummaryOptions) -> Table:
    single = summary.single_visit
    show_percent = options.include_percent and options.include_unaffected
    columns: list[tuple[str, float]] = []
    if single:
        columns.append(("value", 22 * mm))
    else:
        columns += [("baseline", 18 * mm), ("latest", 18 * mm)]
        if options.include_best:
            columns.append(("best", 18 * mm))
        columns.append(("change", 15 * mm))
    if show_percent:
        columns.append(("percent", 24 * mm))
    columns.append(("status", 28 * mm))
    if not single:
        columns.append(("trend", 18 * mm))

    widths = [CONTENT_WIDTH - sum(w for _, w in columns)] + [w for _, w in columns]
    titles = {
        "value": text("Value", HEAD_RIGHT),
        "baseline": text("Baseline", HEAD_RIGHT),
        "latest": text("Latest", HEAD_RIGHT),
        "best": text("Best", HEAD_RIGHT),
        "change": text("Change", HEAD_RIGHT),
        "percent": markup(
            "% of unaffected"
            + ("" if single else "<br/><font size=7>baseline -> latest</font>"),
            HEAD_RIGHT,
        ),
        "status": text("Status", HEAD),
        "trend": text("Trend", HEAD),
    }
    data: list[list[object]] = [[text("Metric", HEAD)] + [titles[name] for name, _ in columns]]
    style = base_table_style(1)

    for label, metrics in overview_groups(summary):
        style += group_style(len(data))
        data.append([text(label, CELL_BOLD)] + [""] * len(columns))
        for item in metrics:
            metric = item.metric
            row: list[object] = [text(metric_title(metric), CELL)]
            for name, width in columns:
                if name in ("value", "baseline"):
                    row.append(value_with_date(
                        format_value(item.baseline.value if item.baseline else None, metric),
                        item.baseline.visit.date if item.baseline else None,
                    ))
                elif name == "latest":
                    latest = item.latest if item.has_trend else None
                    row.append(value_with_date(
                        format_value(latest.value if latest else None, metric),
                        latest.visit.date if latest else None,
                    ))
                elif name == "best":
                    best = item.best if item.has_trend else None
                    row.append(value_with_date(
                        format_value(best.value if best else None, metric),
                        best.visit.date if best else None,
                    ))
                elif name == "change":
                    row.append(text(format_change(item.change, metric), CELL_RIGHT))
                elif name == "percent":
                    row.append(text(percent_pair(item), CELL_RIGHT))
                elif name == "status":
                    row.append(status_badge(item.status, width - 2.4 * mm, 8))
                else:
                    line = sparkline(
                        item.affected, options.start, options.end, SPARK_WIDTH, SPARK_HEIGHT
                    )
                    row.append(line if line is not None else DASH)
            data.append(row)

    table = Table(data, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle(style))
    return table


def overview_note(summary: PatientSummary, options: SummaryOptions) -> list[Flowable]:
    if options.trend_value == "pre":
        rule = (
            "Per-visit values use the last pre-session trial of each visit "
            "(unmarked trials count as pre)."
        )
    else:
        rule = (
            "Per-visit values use the best trial of each visit that is not "
            "marked post."
        )
    parts = [rule]
    if THRESHOLDS_ARE_PLACEHOLDERS:
        parts.append("Status thresholds are placeholders.")
    if options.include_percent and options.include_unaffected:
        parts.append("% of unaffected is shown for ranges and maxima only.")
    if not summary.single_visit:
        short = [
            a.action.name for a in summary.actions if 0 < a.trend_visit_count < 2
        ]
        if short:
            parts.append(
                f"{', '.join(short)}: one visit with data, so no change or status "
                "can be given."
            )
    return [Spacer(1, 1.5 * mm), text(" ".join(parts), SMALL)]


def headline_list(summary: PatientSummary) -> list[Flowable]:
    return [
        markup(f"<b>{escape(h.label)}:</b> {escape(h.text)}", BODY)
        for h in summary.headlines
    ]


def arms_label(context: ReportContext, include_unaffected: bool) -> str:
    affected = arm_label(context.affected_side, context.affected_side)
    if not include_unaffected:
        return affected
    unaffected = arm_phrase(other_side(context.affected_side), context.affected_side)
    return f"{affected} and {unaffected}"


def chart_cell(item: MetricSummary, action: ActionSummary, options: SummaryOptions) -> list[Flowable]:
    return [
        text(metric_title(item.metric), CHART_TITLE),
        metric_chart(
            width=CHART_WIDTH,
            height=CHART_HEIGHT,
            start=options.start,
            end=options.end,
            metric=item.metric,
            affected=item.affected,
            unaffected=item.unaffected,
            post=item.post,
            unaffected_post=item.unaffected_post,
            notes=action.notes,
        ),
    ]


def notes_panel(
    notes: Sequence[Note], include_notes: bool, show_post: bool
) -> list[Flowable]:
    panel: list[Flowable] = []
    if include_notes:
        panel.append(text("Notes", CHART_TITLE))
        if len(notes) > NOTES_IN_PANEL_MAX:
            panel.append(text("Trial notes are listed below the charts.", SMALL))
        elif notes:
            panel += note_list(notes, with_year=False)
        else:
            panel.append(text("No trial notes.", SMALL))
    if show_post:
        panel += [
            Spacer(1, 1.5 * mm),
            text("Hollow markers are post-session values; they are not used for status.", SMALL),
        ]
    return panel


def overflow_notes(notes: Sequence[Note]) -> list[Flowable]:
    if len(notes) <= NOTES_IN_PANEL_MAX:
        return []
    return [Spacer(1, 1.5 * mm), *note_list(notes, with_year=False)]


def chart_grid(cells: list[list[Flowable]]) -> Table:
    rows: list[list[object]] = []
    for start in range(0, len(cells), CHART_COLUMNS):
        row: list[object] = list(cells[start:start + CHART_COLUMNS])
        rows.append(row + [""] * (CHART_COLUMNS - len(row)))
    table = Table(rows, colWidths=[CHART_CELL_WIDTH] * CHART_COLUMNS)
    style: list[tuple[object, ...]] = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), CHART_PADDING),
        ("RIGHTPADDING", (0, 0), (-1, -1), CHART_PADDING),
        ("TOPPADDING", (0, 0), (-1, -1), CHART_PADDING),
        ("BOTTOMPADDING", (0, 0), (-1, -1), CHART_PADDING),
    ]
    for index in range(len(cells)):
        column, row_index = index % CHART_COLUMNS, index // CHART_COLUMNS
        style.append(("BOX", (column, row_index), (column, row_index), 0.5, LIGHT_RULE))
    table.setStyle(TableStyle(style))
    return table


def section_legend(context: ReportContext, options: SummaryOptions, notes: bool) -> Flowable:
    unaffected = other_side(context.affected_side)
    return legend(
        LegendOptions(
            affected_label=f"{arm_label(context.affected_side, context.affected_side)}, per visit",
            unaffected_label=(
                arm_label(unaffected, context.affected_side) if options.include_unaffected else None
            ),
            show_post=options.show_post,
            show_notes=notes,
        ),
        CONTENT_WIDTH,
        8,
    )


def section_heading(name: str, meta: str) -> list[Flowable]:
    return [
        text(name, ParagraphStyle("SectionTitle", parent=HEADING, spaceBefore=0)),
        text(meta, SMALL),
        Spacer(1, 1.5 * mm),
    ]


def date_span(first: date | None, last: date | None) -> str:
    if first is None or last is None:
        return ""
    if first == last:
        return format_short_date(first)
    return f"{format_short_date(first)} - {format_short_date(last)}"


def functional_section(
    action: ActionSummary, context: ReportContext, options: SummaryOptions
) -> Flowable:
    visits = action.trend_visit_count
    meta = (
        f"{arms_label(context, options.include_unaffected)} | "
        f"{visits} visit{'' if visits == 1 else 's'} with data | "
        f"{date_span(action.first_date, action.last_date)}"
    )
    cells = [chart_cell(item, action, options) for item in action.metrics]
    if options.include_notes or options.show_post:
        cells.append(notes_panel(action.notes, options.include_notes, options.show_post))
    parts: list[Flowable] = section_heading(action.action.name, meta) + [
        section_legend(context, options, bool(action.notes)),
        Spacer(1, 1 * mm),
        chart_grid(cells),
    ]
    parts += overflow_notes(action.notes)
    if action.comment:
        parts += [Spacer(1, 2 * mm), comment_box(comment_label("Clinician comment", context), action.comment)]
    return KeepTogether(_section_frame(parts))


def rom_section(
    actions: Sequence[ActionSummary], context: ReportContext, options: SummaryOptions
) -> Flowable:
    meta = (
        f"{arms_label(context, options.include_unaffected)} | values are the "
        "maximum angle reached, not a range"
    )
    cells = [chart_cell(action.metrics[0], action, options) for action in actions]
    notes = [note for action in actions for note in action.notes]
    if options.include_notes or options.show_post:
        cells.append(notes_panel(notes, options.include_notes, options.show_post))
    parts: list[Flowable] = section_heading("Range of motion", meta) + [
        section_legend(context, options, bool(notes)),
        Spacer(1, 1 * mm),
        chart_grid(cells),
    ]
    parts += overflow_notes(notes)
    for action in actions:
        if action.comment:
            parts += [
                Spacer(1, 2 * mm),
                comment_box(
                    comment_label(f"Clinician comment ({action.action.name})", context),
                    action.comment,
                ),
            ]
    return KeepTogether(_section_frame(parts))


def _section_frame(parts: list[Flowable]) -> list[Flowable]:
    rule = Table([[""]], colWidths=[CONTENT_WIDTH], rowHeights=[2 * mm])
    rule.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1, INK)]))
    return [rule, *parts, Spacer(1, 5 * mm)]


def method_page(summary: PatientSummary, options: SummaryOptions) -> list[Flowable]:
    metrics: list[Metric] = []
    for action in summary.actions:
        for item in action.metrics:
            if item.metric not in metrics:
                metrics.append(item.metric)
    definition_mark = " [placeholder]" if DEFINITIONS_ARE_PLACEHOLDERS else ""
    threshold_mark = " (placeholder)" if THRESHOLDS_ARE_PLACEHOLDERS else ""
    protocol_mark = " [placeholder]" if RECORDING_PROTOCOL_IS_PLACEHOLDER else ""

    glossary: list[list[object]] = [[
        text("Metric", HEAD), text("What it measures", HEAD), text("Unit", HEAD), text("Better is", HEAD),
    ]]
    for metric in metrics:
        glossary.append([
            text(metric.label, CELL),
            text(metric.definition + definition_mark, CELL),
            text(metric.unit, CELL),
            text(metric.better.capitalize(), CELL),
        ])
    glossary_table = Table(
        glossary, colWidths=[48 * mm, CONTENT_WIDTH - 88 * mm, 18 * mm, 22 * mm], repeatRows=1
    )
    glossary_table.setStyle(TableStyle(base_table_style(1)))

    thresholds: list[list[object]] = [[text("Metric", HEAD), text("Threshold", HEAD_RIGHT)]]
    for metric in metrics:
        threshold = f"{metric.threshold:g} {metric.unit}{threshold_mark}"
        thresholds.append([text(metric.label, CELL), text(threshold, CELL_RIGHT)])
    threshold_table = Table(thresholds, colWidths=[70 * mm, 45 * mm], repeatRows=1, hAlign="LEFT")
    threshold_table.setStyle(TableStyle(base_table_style(1)))

    if options.trend_value == "pre":
        choice = (
            "the last trial marked pre, or the last unmarked trial if no trial in "
            "that visit is marked pre"
        )
    else:
        choice = (
            "the best trial of the visit that is not marked post, taking each "
            "metric's direction of better into account"
        )
    return [
        PageBreak(),
        text("Method and glossary", TITLE),
        text("Metrics", HEADING),
        glossary_table,
        text("Recording protocol", HEADING),
        text(f"{RECORDING_PROTOCOL}{protocol_mark} {ACTIVE_MOVEMENT_ONLY}", BODY),
        text("How status is decided", HEADING),
        text(
            f"For each visit, one value is used per action, metric and arm: {choice}. "
            "Post-session values are shown on the charts only and are never used for "
            "baseline, latest or status.",
            BODY,
        ),
        Spacer(1, 1.5 * mm),
        markup(
            "Change is latest minus baseline, in the metric's own unit; no percentage "
            "improvement is calculated. Status is <b>Improving</b> or <b>Declining</b> "
            "when the change is larger than the metric's threshold in the better or "
            "worse direction, and <b>Plateau</b> otherwise. If the last three per-visit "
            "values all lie within the threshold of each other, the status is Plateau "
            "whatever the overall change. Fewer than two visits with a value gives "
            "<b>Insufficient data</b>.",
            BODY,
        ),
        Spacer(1, 1.5 * mm),
        text(
            "% of unaffected side is the affected arm's value divided by the unaffected "
            "arm's value for the same action, metric and visit. It is given for ranges "
            "and maxima only, where higher is better.",
            BODY,
        ),
        Spacer(1, 2 * mm),
        threshold_table,
        text("Reading the numbers", HEADING),
        text(
            "Functional task metrics are ranges of movement during a task. Range of "
            "motion metrics are the maximum angle reached in a single-joint movement. "
            "The two are not comparable with each other. Values from different actions, "
            "metrics or arms are never averaged together.",
            BODY,
        ),
    ]


def build_patient_summary(
    context: ReportContext, summary: PatientSummary, options: SummaryOptions
) -> bytes:
    title = f"Upper limb movement summary - {options.audience}"
    story: list[Flowable] = [header_block(context), Spacer(1, 4 * mm), text(title, TITLE)]

    if options.summary_text.strip():
        story += [
            comment_box(comment_label("Clinician summary", context), options.summary_text.strip()),
            Spacer(1, 1 * mm),
        ]

    if summary.single_visit:
        story.append(
            text(
                "Only one visit is in scope, so baseline and latest are the same visit. "
                "Values are shown without change, status or charts; choose a date range "
                "with two or more visits to see trends.",
                BODY,
            )
        )
    else:
        story.append(text("Headlines (affected arm)", HEADING))
        story += headline_list(summary)

    if options.include_overview:
        story += [text("Overview", HEADING), overview_table(summary, options)]
        story += overview_note(summary, options)

    charted: set[str] = set()
    if options.include_charts and not summary.single_visit:
        sections: list[Flowable] = []
        functional = [
            a for a in summary.actions
            if a.action.category == "functional" and a.trend_visit_count >= 2
        ]
        rom = [
            a for a in summary.actions
            if a.action.category == "rom" and a.trend_visit_count >= 2
        ]
        for action in functional:
            sections.append(functional_section(action, context, options))
            charted.add(action.action.value)
        if rom:
            sections.append(rom_section(rom, context, options))
            charted.update(a.action.value for a in rom)
        if sections:
            story.append(PageBreak())
            story += sections

    remaining = [a for a in summary.actions if a.comment and a.action.value not in charted]
    if remaining:
        story.append(text("Clinician comments", HEADING))
        for action in remaining:
            story += [
                comment_box(
                    comment_label(f"Clinician comment ({action.action.name})", context),
                    action.comment,
                ),
                Spacer(1, 2 * mm),
            ]

    if options.include_method:
        story += method_page(summary, options)

    return render(story, context, "Upper limb movement summary")
