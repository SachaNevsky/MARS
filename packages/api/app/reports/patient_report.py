# packages/api/app/reports/patient_report.py

from datetime import date, datetime
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

PAGE_MARGIN = 20 * mm
TEXT_COLOUR = colors.HexColor("#111827")
SUBTLE_COLOUR = colors.HexColor("#374151")
MUTED_COLOUR = colors.HexColor("#4b5563")

TITLE_STYLE = ParagraphStyle(
    "ReportTitle",
    fontName="Helvetica-Bold",
    fontSize=20,
    leading=24,
    alignment=TA_LEFT,
    textColor=TEXT_COLOUR,
    spaceAfter=4 * mm,
)
PATIENT_STYLE = ParagraphStyle(
    "PatientName",
    fontName="Helvetica",
    fontSize=14,
    leading=18,
    textColor=SUBTLE_COLOUR,
    spaceAfter=8 * mm,
)
LABEL_STYLE = ParagraphStyle(
    "DetailLabel",
    fontName="Helvetica-Bold",
    fontSize=11,
    leading=14,
    textColor=MUTED_COLOUR,
)
VALUE_STYLE = ParagraphStyle(
    "DetailValue",
    fontName="Helvetica",
    fontSize=11,
    leading=14,
    textColor=TEXT_COLOUR,
)


def format_date(value: date) -> str:
    """Format a date as e.g. "5 October 2026"."""
    return f"{value.day} {value:%B %Y}"


def format_datetime(value: datetime) -> str:
    """Format a timezone-aware datetime as e.g. "5 October 2026, 14:32 (BST)"."""
    return f"{value.day} {value:%B %Y, %H:%M} ({value.tzname()})"


def _text(value: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(value), style)


def _details_table(rows: list[tuple[str, str]]) -> Table:
    table = Table(
        [[_text(label, LABEL_STYLE), _text(value, VALUE_STYLE)] for label, value in rows],
        colWidths=[30 * mm, None],
        hAlign="LEFT",
    )
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2 * mm),
            ]
        )
    )
    return table


def build_patient_report(
    *,
    patient_name: str,
    participant_code: str,
    visit_date: date | None,
    generated_at: datetime,
) -> bytes:
    """Build the patient report PDF and return its bytes.

    `visit_date` limits the report to a single visit; `None` means all visits.
    """
    scope = (
        f"Single visit on {format_date(visit_date)}"
        if visit_date is not None
        else "All visits"
    )

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=PAGE_MARGIN,
        rightMargin=PAGE_MARGIN,
        topMargin=PAGE_MARGIN,
        bottomMargin=PAGE_MARGIN,
        title=f"Patient report - {participant_code}",
        author="MARS",
    )
    document.build(
        [
            _text("Patient report", TITLE_STYLE),
            _text(patient_name, PATIENT_STYLE),
            _details_table(
                [
                    ("Generated", format_datetime(generated_at)),
                    ("Exporting", scope),
                ]
            ),
        ]
    )
    return buffer.getvalue()