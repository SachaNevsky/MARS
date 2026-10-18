# packages/api/tests/test_report_compute.py

from datetime import date, datetime, timedelta, timezone

from app.reports.catalogue import ACTIONS_BY_VALUE, FUNCTIONAL_METRICS, ROM_METRICS
from app.reports.compute import (
    DECLINING,
    IMPROVING,
    INSUFFICIENT,
    PLATEAU,
    Phase,
    Selection,
    Side,
    Trial,
    VisitInfo,
    build_patient_summary,
    build_session_tables,
    line_segments,
    pick_post_trial,
    pick_trend_trial,
    status_of,
)

SHOULDER_RANGE = FUNCTIONAL_METRICS[0]
WRIST_UNITS = FUNCTIONAL_METRICS[3]
TRUNK = FUNCTIONAL_METRICS[4]
DRINK = ACTIONS_BY_VALUE["drink_cup"]
FLEXION = ACTIONS_BY_VALUE["shoulder_flexion"]
START = datetime(2026, 9, 1, 9, 0, tzinfo=timezone.utc)


def visit(index: int) -> VisitInfo:
    return VisitInfo(
        id=f"v{index}",
        date=date(2026, 9, 1) + timedelta(days=7 * index),
        started_at=START + timedelta(days=7 * index),
        clinician="Alex Morgan",
    )


def trial(
    visit_index: int,
    minute: int,
    value: float,
    *,
    hand: Side = "right",
    phase: Phase | None = None,
    key: str = SHOULDER_RANGE.key,
    action: str = "drink_cup",
    notes: str = "",
) -> Trial:
    return Trial(
        id=f"t{visit_index}-{minute}-{hand}-{action}",
        visit_id=f"v{visit_index}",
        action=action,
        hand=hand,
        phase=phase,
        recorded_at=START + timedelta(days=7 * visit_index, minutes=minute),
        notes=notes,
        tags=(),
        values={key: value},
    )


def test_trend_uses_last_pre_trial() -> None:
    trials = [
        trial(0, 1, 40, phase="pre"),
        trial(0, 2, 45, phase="pre"),
        trial(0, 3, 60, phase="post"),
        trial(0, 4, 50),
    ]
    picked = pick_trend_trial(trials, SHOULDER_RANGE, "pre")
    assert picked is not None and picked.values[SHOULDER_RANGE.key] == 45


def test_trend_falls_back_to_unmarked_trials() -> None:
    trials = [trial(0, 1, 40), trial(0, 2, 42), trial(0, 3, 60, phase="post")]
    picked = pick_trend_trial(trials, SHOULDER_RANGE, "pre")
    assert picked is not None and picked.values[SHOULDER_RANGE.key] == 42


def test_trend_never_uses_post_only_visits() -> None:
    assert pick_trend_trial([trial(0, 1, 60, phase="post")], SHOULDER_RANGE, "pre") is None
    assert pick_trend_trial([trial(0, 1, 60, phase="post")], SHOULDER_RANGE, "best") is None


def test_best_respects_direction_of_better() -> None:
    higher = [trial(0, 1, 40, phase="pre"), trial(0, 2, 48), trial(0, 3, 90, phase="post")]
    picked = pick_trend_trial(higher, SHOULDER_RANGE, "best")
    assert picked is not None and picked.values[SHOULDER_RANGE.key] == 48

    key = WRIST_UNITS.key
    lower = [trial(0, 1, 9, key=key), trial(0, 2, 6, key=key), trial(0, 3, 8, key=key)]
    picked = pick_trend_trial(lower, WRIST_UNITS, "best")
    assert picked is not None and picked.values[key] == 6


def test_post_value_is_last_post_trial() -> None:
    trials = [trial(0, 1, 40, phase="post"), trial(0, 2, 44, phase="post")]
    picked = pick_post_trial(trials, SHOULDER_RANGE)
    assert picked is not None and picked.values[SHOULDER_RANGE.key] == 44


def test_status_rules() -> None:
    assert status_of([50], SHOULDER_RANGE) == INSUFFICIENT
    assert status_of([40, 50], SHOULDER_RANGE) == IMPROVING
    assert status_of([50, 40], SHOULDER_RANGE) == DECLINING
    assert status_of([50, 52], SHOULDER_RANGE) == PLATEAU
    assert status_of([10, 6], WRIST_UNITS) == IMPROVING
    assert status_of([4, 8], TRUNK) == DECLINING


def test_plateau_rule_takes_precedence() -> None:
    assert status_of([20, 40, 42, 44], SHOULDER_RANGE) == PLATEAU
    assert status_of([20, 30, 40, 50], SHOULDER_RANGE) == IMPROVING


def test_patient_summary_baseline_latest_change_and_percent() -> None:
    visits = [visit(0), visit(1), visit(2)]
    trials = [
        trial(0, 1, 40),
        trial(0, 2, 80, hand="left"),
        trial(1, 1, 45),
        trial(2, 1, 60),
        trial(2, 2, 75, hand="left"),
        trial(2, 3, 70, phase="post"),
    ]
    summary = build_patient_summary(
        visits,
        trials,
        [Selection(DRINK, [SHOULDER_RANGE])],
        affected_side="right",
        mode="pre",
        include_unaffected=True,
        include_post=True,
        include_notes=False,
    )
    item = summary.actions[0].metrics[0]
    assert [p.value for p in item.affected] == [40, 45, 60]
    assert item.baseline is not None and item.baseline.value == 40
    assert item.latest is not None and item.latest.value == 60
    assert item.change == 20
    assert item.percent_baseline == 50
    assert item.percent_latest == 80
    assert [p.value for p in item.post] == [70]
    assert item.status == IMPROVING


def test_percent_is_missing_without_an_unaffected_value() -> None:
    summary = build_patient_summary(
        [visit(0), visit(1)],
        [trial(0, 1, 40), trial(1, 1, 50)],
        [Selection(DRINK, [SHOULDER_RANGE])],
        affected_side="right",
        mode="pre",
        include_unaffected=True,
        include_post=False,
        include_notes=False,
    )
    item = summary.actions[0].metrics[0]
    assert item.percent_baseline is None
    assert item.percent_latest is None


def test_headlines_count_statuses_without_averaging() -> None:
    reach = ACTIONS_BY_VALUE["reach_shelf"]
    trials = [
        trial(0, 1, 40),
        trial(1, 1, 50),
        trial(0, 2, 50, action="reach_shelf"),
        trial(1, 2, 49, action="reach_shelf"),
        trial(0, 3, 100, key=ROM_METRICS["shoulder_flexion"].key, action="shoulder_flexion"),
        trial(1, 3, 120, key=ROM_METRICS["shoulder_flexion"].key, action="shoulder_flexion"),
    ]
    summary = build_patient_summary(
        [visit(0), visit(1)],
        trials,
        [
            Selection(DRINK, [SHOULDER_RANGE]),
            Selection(reach, [SHOULDER_RANGE]),
            Selection(FLEXION, [ROM_METRICS["shoulder_flexion"]]),
        ],
        affected_side="right",
        mode="pre",
        include_unaffected=False,
        include_post=False,
        include_notes=False,
    )
    lines = {h.label: h.text for h in summary.headlines}
    assert lines["Shoulder flexion range"] == "improving in 1 of 2 functional tasks"
    assert lines["Max shoulder flexion"] == "improving"


def test_single_visit_has_insufficient_data() -> None:
    summary = build_patient_summary(
        [visit(0)],
        [trial(0, 1, 40)],
        [Selection(DRINK, [SHOULDER_RANGE])],
        affected_side="right",
        mode="pre",
        include_unaffected=False,
        include_post=False,
        include_notes=False,
    )
    assert summary.single_visit
    item = summary.actions[0].metrics[0]
    assert item.status == INSUFFICIENT
    assert item.change is None


def test_line_breaks_across_more_than_one_missing_value() -> None:
    visits = [visit(i) for i in range(4)]
    trials = [trial(i, 1, 40 + i) for i in (0, 3)] + [
        trial(i, 2, 80, hand="left") for i in range(4)
    ]
    summary = build_patient_summary(
        visits,
        trials,
        [Selection(DRINK, [SHOULDER_RANGE])],
        affected_side="right",
        mode="pre",
        include_unaffected=True,
        include_post=False,
        include_notes=False,
    )
    segments = line_segments(summary.actions[0].metrics[0].affected)
    assert [[p.visit.id for p in s] for s in segments] == [["v0"], ["v3"]]


def test_line_joins_visits_where_the_action_was_assessed() -> None:
    visits = [visit(i) for i in range(6)]
    trials = [trial(i, 1, 40 + i) for i in (0, 3, 5)]
    summary = build_patient_summary(
        visits,
        trials,
        [Selection(DRINK, [SHOULDER_RANGE])],
        affected_side="right",
        mode="pre",
        include_unaffected=False,
        include_post=False,
        include_notes=False,
    )
    segments = line_segments(summary.actions[0].metrics[0].affected)
    assert [[p.visit.id for p in s] for s in segments] == [["v0", "v3", "v5"]]


def test_notes_are_deduplicated_and_numbered_across_actions() -> None:
    trials = [
        trial(0, 1, 40, notes="KTape applied"),
        trial(0, 2, 41, notes="KTape applied"),
        trial(1, 1, 50),
        trial(0, 3, 100, key=ROM_METRICS["shoulder_flexion"].key,
              action="shoulder_flexion", notes="Fatigued"),
    ]
    summary = build_patient_summary(
        [visit(0), visit(1)],
        trials,
        [
            Selection(DRINK, [SHOULDER_RANGE]),
            Selection(FLEXION, [ROM_METRICS["shoulder_flexion"]]),
        ],
        affected_side="right",
        mode="pre",
        include_unaffected=False,
        include_post=False,
        include_notes=True,
    )
    assert [(n.number, n.text) for n in summary.actions[0].notes] == [(1, "KTape applied")]
    assert [(n.number, n.text) for n in summary.actions[1].notes] == [(2, "Fatigued")]


def test_session_change_row_uses_last_pre_and_last_post() -> None:
    trials = [
        trial(0, 1, 40, phase="pre"),
        trial(0, 2, 42, phase="pre"),
        trial(0, 3, 80, hand="left", phase="pre"),
        trial(0, 4, 50, phase="post", notes="KTape applied"),
    ]
    tables = build_session_tables(
        visit(0),
        trials,
        [Selection(DRINK, [SHOULDER_RANGE])],
        affected_side="right",
        include_unaffected=True,
        show_change=True,
        include_percent=True,
        include_notes=True,
    )
    rows = tables.functional[0].rows
    assert [r.number for r in rows] == [1, 2, 3, 4, None]
    change = rows[-1]
    assert change.is_change
    assert change.values[SHOULDER_RANGE.key] == 8
    assert change.footnote == "a"
    assert "trial 2" in tables.footnotes[0].text and "trial 4" in tables.footnotes[0].text
    assert rows[0].percents[SHOULDER_RANGE.key] == 50
    assert rows[3].percents[SHOULDER_RANGE.key] == 62.5
    assert rows[3].note == 1
    assert tables.notes[0].text == "KTape applied"


def test_session_without_change_or_unaffected() -> None:
    trials = [
        trial(0, 1, 40, phase="pre"),
        trial(0, 2, 80, hand="left", phase="pre"),
        trial(0, 3, 50, phase="post"),
    ]
    tables = build_session_tables(
        visit(0),
        trials,
        [Selection(DRINK, [SHOULDER_RANGE])],
        affected_side="right",
        include_unaffected=False,
        show_change=False,
        include_percent=False,
        include_notes=False,
    )
    rows = tables.functional[0].rows
    assert [r.number for r in rows] == [1, 2]
    assert all(not r.is_change for r in rows)
    assert all(r.side == "right" for r in rows)
