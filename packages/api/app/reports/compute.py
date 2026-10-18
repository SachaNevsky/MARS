# packages/api/app/reports/compute.py

"""Calculations behind the export PDFs.

Kept apart from the rendering so they can be unit tested: nothing here
touches the database or ReportLab. Values are never averaged or combined
across actions, metrics or arms.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from string import ascii_lowercase
from typing import Literal

from app.reports.catalogue import FUNCTIONAL_METRICS, Action, Metric

Side = Literal["left", "right"]
Phase = Literal["pre", "post"]
TrendValue = Literal["pre", "best"]
Status = Literal["Improving", "Plateau", "Declining", "Insufficient data"]

IMPROVING: Status = "Improving"
PLATEAU: Status = "Plateau"
DECLINING: Status = "Declining"
INSUFFICIENT: Status = "Insufficient data"

PLATEAU_WINDOW = 3
MAX_MISSING_VISITS_IN_LINE = 1


@dataclass(frozen=True)
class VisitInfo:
    id: str
    date: date
    started_at: datetime
    clinician: str


@dataclass(frozen=True)
class Trial:
    id: str
    visit_id: str
    action: str
    hand: Side
    phase: Phase | None
    recorded_at: datetime
    notes: str
    tags: tuple[str, ...]
    values: Mapping[str, float]


@dataclass(frozen=True)
class Selection:
    action: Action
    metrics: list[Metric]
    comment: str = ""


@dataclass(frozen=True)
class Note:
    number: int
    date: date
    text: str


@dataclass(frozen=True)
class Point:
    visit_index: int
    visit: VisitInfo
    value: float
    trial: Trial


@dataclass(frozen=True)
class MetricSummary:
    metric: Metric
    affected: list[Point]
    unaffected: list[Point]
    post: list[Point]
    unaffected_post: list[Point]
    baseline: Point | None
    latest: Point | None
    best: Point | None
    change: float | None
    percent_baseline: float | None
    percent_latest: float | None
    status: Status

    @property
    def has_trend(self) -> bool:
        return len(self.affected) >= 2


@dataclass(frozen=True)
class ActionSummary:
    action: Action
    metrics: list[MetricSummary]
    visit_count: int
    first_date: date | None
    last_date: date | None
    notes: list[Note]
    comment: str

    @property
    def trend_visit_count(self) -> int:
        return max((len(m.affected) for m in self.metrics), default=0)


@dataclass(frozen=True)
class Headline:
    label: str
    text: str


@dataclass(frozen=True)
class PatientSummary:
    visits: list[VisitInfo]
    actions: list[ActionSummary]
    headlines: list[Headline]

    @property
    def single_visit(self) -> bool:
        return len(self.visits) < 2


@dataclass(frozen=True)
class SessionRow:
    number: int | None
    trial: Trial | None
    side: Side
    affected: bool
    values: dict[str, float | None]
    percents: dict[str, float | None]
    note: int | None
    footnote: str | None

    @property
    def is_change(self) -> bool:
        return self.trial is None


@dataclass(frozen=True)
class SessionGroup:
    action: Action
    metrics: list[Metric]
    rows: list[SessionRow]


@dataclass(frozen=True)
class Footnote:
    marker: str
    text: str


@dataclass(frozen=True)
class SessionTables:
    functional: list[SessionGroup]
    rom: list[SessionGroup]
    notes: list[Note]
    footnotes: list[Footnote]


def other_side(side: Side) -> Side:
    return "left" if side == "right" else "right"


def side_letter(side: Side) -> str:
    return "L" if side == "left" else "R"


def arm_label(side: Side, affected_side: Side) -> str:
    kind = "Affected" if side == affected_side else "Unaffected"
    return f"{kind} ({side_letter(side)})"


def arm_phrase(side: Side, affected_side: Side) -> str:
    kind = "affected" if side == affected_side else "unaffected"
    return f"{kind} ({side_letter(side)})"


def note_text(trial: Trial) -> str:
    """A trial's notes verbatim, followed by its tags."""
    notes = trial.notes.strip()
    tags = ", ".join(tag for tag in trial.tags if tag.strip())
    if notes and tags:
        return f"{notes} ({tags})"
    return notes or tags


def is_better(candidate: float, current: float, metric: Metric) -> bool:
    if metric.better == "higher":
        return candidate > current
    return candidate < current


def chronological(trials: Sequence[Trial]) -> list[Trial]:
    return sorted(trials, key=lambda t: t.recorded_at)


def trend_pool(trials: Sequence[Trial]) -> list[Trial]:
    """Trials marked pre, or the unmarked ones when none are marked pre."""
    pre = [t for t in trials if t.phase == "pre"]
    if pre:
        return chronological(pre)
    return chronological([t for t in trials if t.phase is None])


def _with_value(trials: Sequence[Trial], key: str) -> list[Trial]:
    return [t for t in trials if key in t.values]


def pick_trend_trial(
    trials: Sequence[Trial], metric: Metric, mode: TrendValue
) -> Trial | None:
    """The trial that gives a visit's trend value for one metric.

    "pre" takes the last pre trial (unmarked trials count as pre when none is
    marked). "best" takes the best trial that is not marked post. Post trials
    are never used.
    """
    candidates = _with_value(trials, metric.key)
    if mode == "pre":
        pool = trend_pool(candidates)
        return pool[-1] if pool else None
    best: Trial | None = None
    for trial in chronological([t for t in candidates if t.phase != "post"]):
        if best is None or is_better(
            trial.values[metric.key], best.values[metric.key], metric
        ):
            best = trial
    return best


def pick_post_trial(trials: Sequence[Trial], metric: Metric) -> Trial | None:
    posts = chronological(
        [t for t in _with_value(trials, metric.key) if t.phase == "post"]
    )
    return posts[-1] if posts else None


def _trials_for(
    trials: Sequence[Trial], visit_id: str, action: str, hand: Side
) -> list[Trial]:
    return [
        t
        for t in trials
        if t.visit_id == visit_id and t.action == action and t.hand == hand
    ]


def per_visit_points(
    visits: Sequence[VisitInfo],
    trials: Sequence[Trial],
    action: str,
    hand: Side,
    metric: Metric,
    mode: TrendValue,
) -> list[Point]:
    points: list[Point] = []
    for index, visit in enumerate(visits):
        trial = pick_trend_trial(
            _trials_for(trials, visit.id, action, hand), metric, mode
        )
        if trial is not None:
            points.append(Point(index, visit, trial.values[metric.key], trial))
    return points


def post_points(
    visits: Sequence[VisitInfo],
    trials: Sequence[Trial],
    action: str,
    hand: Side,
    metric: Metric,
) -> list[Point]:
    points: list[Point] = []
    for index, visit in enumerate(visits):
        trial = pick_post_trial(_trials_for(trials, visit.id, action, hand), metric)
        if trial is not None:
            points.append(Point(index, visit, trial.values[metric.key], trial))
    return points


def status_of(values: Sequence[float], metric: Metric) -> Status:
    """Trend status from per-visit values in date order.

    Plateau takes precedence when the last three values all lie within the
    threshold of each other.
    """
    if len(values) < 2:
        return INSUFFICIENT
    recent = values[-PLATEAU_WINDOW:]
    if len(recent) == PLATEAU_WINDOW and max(recent) - min(recent) <= metric.threshold:
        return PLATEAU
    change = values[-1] - values[0]
    gain = change if metric.better == "higher" else -change
    if gain > metric.threshold:
        return IMPROVING
    if gain < -metric.threshold:
        return DECLINING
    return PLATEAU


def best_point(points: Sequence[Point], metric: Metric) -> Point | None:
    best: Point | None = None
    for point in points:
        if best is None or is_better(point.value, best.value, metric):
            best = point
    return best


def percent_of_unaffected(
    point: Point | None, unaffected: Sequence[Point]
) -> float | None:
    """Affected value as a percentage of the unaffected value at the same visit."""
    if point is None:
        return None
    match = next(
        (u for u in unaffected if u.visit_index == point.visit_index), None
    )
    if match is None or match.value <= 0:
        return None
    return 100 * point.value / match.value


def summarise_metric(
    visits: Sequence[VisitInfo],
    trials: Sequence[Trial],
    action: str,
    metric: Metric,
    affected_side: Side,
    mode: TrendValue,
    include_unaffected: bool,
    include_post: bool,
) -> MetricSummary:
    unaffected_side = other_side(affected_side)
    affected = per_visit_points(visits, trials, action, affected_side, metric, mode)
    unaffected = (
        per_visit_points(visits, trials, action, unaffected_side, metric, mode)
        if include_unaffected
        else []
    )
    post = (
        post_points(visits, trials, action, affected_side, metric)
        if include_post
        else []
    )
    unaffected_post = (
        post_points(visits, trials, action, unaffected_side, metric)
        if include_post and include_unaffected
        else []
    )
    baseline = affected[0] if affected else None
    latest = affected[-1] if affected else None
    has_trend = len(affected) >= 2
    change = (
        latest.value - baseline.value
        if has_trend and latest is not None and baseline is not None
        else None
    )
    show_percent = metric.percent_of_unaffected and include_unaffected
    return MetricSummary(
        metric=metric,
        affected=affected,
        unaffected=unaffected,
        post=post,
        unaffected_post=unaffected_post,
        baseline=baseline,
        latest=latest,
        best=best_point(affected, metric),
        change=change,
        percent_baseline=(
            percent_of_unaffected(baseline, unaffected) if show_percent else None
        ),
        percent_latest=(
            percent_of_unaffected(latest, unaffected)
            if show_percent and has_trend
            else None
        ),
        status=status_of([p.value for p in affected], metric),
    )


def collect_notes(
    trials: Sequence[Trial], visits: Sequence[VisitInfo], first_number: int
) -> list[Note]:
    """Distinct trial notes in date order, numbered from `first_number`."""
    dates = {visit.id: visit.date for visit in visits}
    seen: set[tuple[date, str]] = set()
    notes: list[Note] = []
    for trial in chronological(trials):
        text = note_text(trial)
        day = dates.get(trial.visit_id)
        if not text or day is None or (day, text) in seen:
            continue
        seen.add((day, text))
        notes.append(Note(first_number + len(notes), day, text))
    return notes


def line_segments(points: Sequence[Point]) -> list[list[Point]]:
    """Split points where more than one visit in a row has no value.

    Point indexes count only the visits where the action was assessed, so a
    visit where the action was not done is not a missing value.
    """
    segments: list[list[Point]] = []
    for point in points:
        last = segments[-1][-1] if segments else None
        if (
            last is not None
            and point.visit_index - last.visit_index <= MAX_MISSING_VISITS_IN_LINE + 1
        ):
            segments[-1].append(point)
        else:
            segments.append([point])
    return segments


def _count(statuses: Sequence[Status], status: Status) -> int:
    return sum(1 for s in statuses if s == status)


def headlines(actions: Sequence[ActionSummary]) -> list[Headline]:
    """Status counts per functional metric, and one line per RoM metric.

    This counts statuses; it never averages values across actions.
    """
    functional = [a for a in actions if a.action.category == "functional"]
    lines: list[Headline] = []
    for metric in FUNCTIONAL_METRICS:
        statuses = [
            m.status
            for a in functional
            for m in a.metrics
            if m.metric.key == metric.key
        ]
        if not statuses:
            continue
        total = len(statuses)
        noun = "functional task" if total == 1 else "functional tasks"
        parts = [f"improving in {_count(statuses, IMPROVING)} of {total} {noun}"]
        declining = _count(statuses, DECLINING)
        insufficient = _count(statuses, INSUFFICIENT)
        if declining:
            parts.append(f"declining in {declining}")
        if insufficient:
            parts.append(f"insufficient data in {insufficient}")
        lines.append(Headline(metric.label, "; ".join(parts)))
    for action in actions:
        if action.action.category != "rom":
            continue
        for summary in action.metrics:
            lines.append(Headline(summary.metric.label, summary.status.lower()))
    return lines


def build_patient_summary(
    visits: Sequence[VisitInfo],
    trials: Sequence[Trial],
    selections: Sequence[Selection],
    affected_side: Side,
    mode: TrendValue,
    include_unaffected: bool,
    include_post: bool,
    include_notes: bool,
) -> PatientSummary:
    visit_list = list(visits)
    sides = {affected_side, other_side(affected_side)} if include_unaffected else {
        affected_side
    }
    summaries: list[ActionSummary] = []
    next_note = 1
    for selection in selections:
        value = selection.action.value
        action_trials = [t for t in trials if t.action == value and t.hand in sides]
        visit_ids = {t.visit_id for t in action_trials}
        dated = [v for v in visit_list if v.id in visit_ids]
        notes = (
            collect_notes(action_trials, visit_list, next_note) if include_notes else []
        )
        next_note += len(notes)
        summaries.append(
            ActionSummary(
                action=selection.action,
                metrics=[
                    summarise_metric(
                        dated,
                        action_trials,
                        value,
                        metric,
                        affected_side,
                        mode,
                        include_unaffected,
                        include_post,
                    )
                    for metric in selection.metrics
                ],
                visit_count=len(dated),
                first_date=dated[0].date if dated else None,
                last_date=dated[-1].date if dated else None,
                notes=notes,
                comment=selection.comment.strip(),
            )
        )
    return PatientSummary(
        visits=visit_list, actions=summaries, headlines=headlines(summaries)
    )


def matching_unaffected_trial(
    trial: Trial, unaffected: Sequence[Trial], key: str
) -> Trial | None:
    """The unaffected trial to compare with, matching pre/post where possible."""
    candidates = chronological(_with_value(unaffected, key))
    same_phase = [u for u in candidates if u.phase == trial.phase]
    same_side_of_intervention = [
        u for u in candidates if (u.phase == "post") == (trial.phase == "post")
    ]
    pool = same_phase or same_side_of_intervention or candidates
    return pool[-1] if pool else None


def _difference(after: Trial, before: Trial, key: str) -> float | None:
    if key not in after.values or key not in before.values:
        return None
    return after.values[key] - before.values[key]


def build_session_tables(
    visit: VisitInfo,
    trials: Sequence[Trial],
    selections: Sequence[Selection],
    affected_side: Side,
    include_unaffected: bool,
    show_change: bool,
    include_percent: bool,
    include_notes: bool,
) -> SessionTables:
    selected = {s.action.value for s in selections}
    included = chronological(
        [
            t
            for t in trials
            if t.visit_id == visit.id
            and t.action in selected
            and (t.hand == affected_side or include_unaffected)
        ]
    )
    numbers = {t.id: index + 1 for index, t in enumerate(included)}

    notes: list[Note] = []
    note_numbers: dict[str, int] = {}
    if include_notes:
        by_text: dict[str, int] = {}
        for trial in included:
            text = note_text(trial)
            if not text:
                continue
            if text not in by_text:
                by_text[text] = len(by_text) + 1
                notes.append(Note(by_text[text], visit.date, text))
            note_numbers[trial.id] = by_text[text]

    functional: list[SessionGroup] = []
    rom: list[SessionGroup] = []
    unaffected_side = other_side(affected_side)

    for selection in selections:
        action_trials = [t for t in included if t.action == selection.action.value]
        unaffected_trials = [t for t in action_trials if t.hand == unaffected_side]
        percent_keys = [
            m.key
            for m in selection.metrics
            if include_percent and include_unaffected and m.percent_of_unaffected
        ]
        rows: list[SessionRow] = []
        for trial in action_trials:
            affected = trial.hand == affected_side
            percents: dict[str, float | None] = {}
            if affected:
                for key in percent_keys:
                    match = matching_unaffected_trial(trial, unaffected_trials, key)
                    value = trial.values.get(key)
                    other = match.values.get(key) if match is not None else None
                    percents[key] = (
                        100 * value / other
                        if value is not None and other is not None and other > 0
                        else None
                    )
            rows.append(
                SessionRow(
                    number=numbers[trial.id],
                    trial=trial,
                    side=trial.hand,
                    affected=affected,
                    values={m.key: trial.values.get(m.key) for m in selection.metrics},
                    percents=percents,
                    note=note_numbers.get(trial.id),
                    footnote=None,
                )
            )

        if show_change:
            for side in (affected_side, unaffected_side):
                arm_trials = [t for t in action_trials if t.hand == side]
                pre_pool = trend_pool(arm_trials)
                posts = chronological([t for t in arm_trials if t.phase == "post"])
                if not pre_pool or not posts:
                    continue
                before, after = pre_pool[-1], posts[-1]
                explanation: str | None = None
                if len(pre_pool) > 1 or len(posts) > 1 or before.phase is None:
                    counted = " (unmarked, counted as pre)" if before.phase is None else ""
                    explanation = (
                        f"{selection.action.name}, {arm_phrase(side, affected_side)}: "
                        f"the change uses the last pre trial{counted} (trial "
                        f"{numbers[before.id]}) and the last post trial "
                        f"(trial {numbers[after.id]})."
                    )
                change_row = SessionRow(
                    number=None,
                    trial=None,
                    side=side,
                    affected=side == affected_side,
                    values={
                        m.key: _difference(after, before, m.key)
                        for m in selection.metrics
                    },
                    percents={},
                    note=None,
                    footnote=explanation,
                )
                position = next(
                    index
                    for index, row in enumerate(rows)
                    if row.trial is not None and row.trial.id == after.id
                )
                rows.insert(position + 1, change_row)

        if not rows:
            continue
        group = SessionGroup(selection.action, selection.metrics, rows)
        if selection.action.category == "functional":
            functional.append(group)
        else:
            rom.append(group)

    functional, rom, footnotes = _assign_footnotes(functional, rom)
    return SessionTables(functional, rom, notes, footnotes)


def _assign_footnotes(
    functional: list[SessionGroup], rom: list[SessionGroup]
) -> tuple[list[SessionGroup], list[SessionGroup], list[Footnote]]:
    """Replace change-row explanations with letters, in the order printed."""
    footnotes: list[Footnote] = []

    def relabel(groups: list[SessionGroup]) -> list[SessionGroup]:
        result: list[SessionGroup] = []
        for group in groups:
            rows: list[SessionRow] = []
            for row in group.rows:
                if row.is_change and row.footnote:
                    marker = ascii_lowercase[len(footnotes) % len(ascii_lowercase)]
                    footnotes.append(Footnote(marker, row.footnote))
                    row = replace(row, footnote=marker)
                rows.append(row)
            result.append(SessionGroup(group.action, group.metrics, rows))
        return result

    relabelled_functional = relabel(functional)
    relabelled_rom = relabel(rom)
    return relabelled_functional, relabelled_rom, footnotes
