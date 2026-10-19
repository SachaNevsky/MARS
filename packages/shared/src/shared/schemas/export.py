# packages/shared/src/shared/schemas/export.py

import uuid
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field

ExportAudience = Literal["session", "handover", "progress", "patient"]
ExportSide = Literal["left", "right"]
ExportTrendValue = Literal["pre", "best"]

SUMMARY_MAX_LENGTH = 600
RECOMMENDATION_MAX_LENGTH = 600
ACTION_COMMENT_MAX_LENGTH = 300


class ExportVisitScope(BaseModel):
    kind: Literal["visit"]
    visit_id: uuid.UUID


class ExportRangeScope(BaseModel):
    """An inclusive date range; every visit dated within it is included."""

    kind: Literal["range"]
    date_from: date
    date_to: date


ExportScope = Annotated[
    ExportVisitScope | ExportRangeScope, Field(discriminator="kind")
]


class ExportAction(BaseModel):
    """One selected action.

    `metrics` lists the summary keys to report for a functional task and must
    be empty for a range of motion action, which has one fixed metric.
    """

    action: str = Field(max_length=50)
    metrics: list[str] = Field(default_factory=list, max_length=20)
    comment: str = Field(default="", max_length=ACTION_COMMENT_MAX_LENGTH)


class ExportRequest(BaseModel):
    """Options for generating a patient PDF export.

    Only the shape is checked here. The rules that combine fields, such as an
    audience that needs a single visit, are checked by the API so it can
    return a readable message.
    """

    audience: ExportAudience
    scope: ExportScope
    actions: list[ExportAction] = Field(max_length=20)
    affected_side: ExportSide | None = None
    include_unaffected: bool = True
    trend_value: ExportTrendValue = "pre"
    show_post: bool = False
    show_change: bool = False
    include_trial_notes: bool = True
    include_overview: bool = True
    include_charts: bool = True
    include_method: bool = False
    include_best: bool = False
    include_percent_unaffected: bool = False
    summary_text: str = Field(default="", max_length=SUMMARY_MAX_LENGTH)
    recommendation: str = Field(default="", max_length=RECOMMENDATION_MAX_LENGTH)
    timezone: str = Field(default="UTC", max_length=64)
