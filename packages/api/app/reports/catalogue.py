# packages/api/app/reports/catalogue.py

"""Actions and metrics that can appear in an export, defined in one place.

Labels, units and the direction of "better" mirror
`frontend/src/features/visits/metrics.ts` and `actions.tsx`; keep them in step.

`THRESHOLDS` and `DEFINITIONS` hold placeholder values. Thresholds will be
replaced with measurement error values from the validation study, and the
definitions with agreed clinical wording. While the matching
`*_ARE_PLACEHOLDERS` flag is true, the PDF marks them as placeholders.
"""

from dataclasses import dataclass
from typing import Literal

Better = Literal["higher", "lower"]
Category = Literal["functional", "rom"]

THRESHOLDS_ARE_PLACEHOLDERS = False
DEFINITIONS_ARE_PLACEHOLDERS = False

RECORDING_PROTOCOL_IS_PLACEHOLDER = False
RECORDING_PROTOCOL = (
    "Each trial is filmed with one camera held still on a stand or stable "
    "surface, with the shoulder, elbow and wrist in frame for the whole "
    "movement. The participant is seated side-on to the camera for drinking, "
    "reaching, picking up a cup, shoulder flexion and elbow movements, and faces "
    "the camera for combing hair, buttoning a shirt and shoulder abduction. "
    "Recording starts just before the movement and stops once it is finished. "
    "No camera distance is set."
)
ACTIVE_MOVEMENT_ONLY = "Active movement only."


@dataclass(frozen=True)
class Metric:
    key: str
    label: str
    short_label: str
    unit: str
    better: Better
    decimals: int
    threshold: float
    definition: str
    percent_of_unaffected: bool


@dataclass(frozen=True)
class Action:
    value: str
    name: str
    category: Category


THRESHOLDS: dict[str, float] = {
    "shoulder flexion rom deg": 5.0,
    "shoulder abduction rom deg": 5.0,
    "elbow flexion rom deg": 5.0,
    "wrist movement units": 2.0,
    "trunk max angular displacement deg": 2.0,
    "shoulder flexion max deg": 5.0,
    "shoulder abduction max deg": 5.0,
    "elbow flexion max deg": 5.0,
}

DEFINITIONS: dict[str, str] = {
    "shoulder flexion rom deg": (
        "Maximum minus minimum sagittal-plane shoulder flexion/extension angle "
        "over the trial."
    ),
    "shoulder abduction rom deg": (
        "Maximum minus minimum frontal-plane shoulder abduction/adduction angle "
        "over the trial."
    ),
    "elbow flexion rom deg": (
        "Maximum minus minimum elbow flexion/extension angle over the trial."
    ),
    "wrist movement units": (
        "Number of wrist speed peaks above threshold, at least 150 ms apart, "
        "across the trial."
    ),
    "trunk max angular displacement deg": (
        "Largest absolute change in trunk inclination from the starting trunk "
        "orientation."
    ),
    "shoulder flexion max deg": "Peak sagittal-plane shoulder flexion angle.",
    "shoulder abduction max deg": "Peak frontal-plane shoulder abduction angle.",
    "elbow flexion max deg": "Peak elbow flexion angle.",
}


def _metric(
    key: str,
    label: str,
    short_label: str,
    unit: str,
    better: Better,
    decimals: int,
    percent_of_unaffected: bool,
) -> Metric:
    return Metric(
        key=key,
        label=label,
        short_label=short_label,
        unit=unit,
        better=better,
        decimals=decimals,
        threshold=THRESHOLDS[key],
        definition=DEFINITIONS[key],
        percent_of_unaffected=percent_of_unaffected,
    )


FUNCTIONAL_METRICS: tuple[Metric, ...] = (
    _metric(
        "shoulder flexion rom deg",
        "Shoulder flexion range",
        "Shoulder flexion range",
        "deg",
        "higher",
        1,
        True,
    ),
    _metric(
        "shoulder abduction rom deg",
        "Shoulder abduction range",
        "Shoulder abduction range",
        "deg",
        "higher",
        1,
        True,
    ),
    _metric(
        "elbow flexion rom deg",
        "Elbow flexion range",
        "Elbow flexion range",
        "deg",
        "higher",
        1,
        True,
    ),
    _metric(
        "wrist movement units",
        "Wrist movement units",
        "Wrist movement units",
        "count",
        "lower",
        0,
        False,
    ),
    _metric(
        "trunk max angular displacement deg",
        "Maximum trunk inclination change",
        "Max trunk incl. change",
        "deg",
        "lower",
        1,
        False,
    ),
)

ROM_METRICS: dict[str, Metric] = {
    "shoulder_flexion": _metric(
        "shoulder flexion max deg",
        "Max shoulder flexion",
        "Max shoulder flexion",
        "deg",
        "higher",
        1,
        True,
    ),
    "shoulder_abduction": _metric(
        "shoulder abduction max deg",
        "Max shoulder abduction",
        "Max shoulder abduction",
        "deg",
        "higher",
        1,
        True,
    ),
    "elbow_flexion": _metric(
        "elbow flexion max deg",
        "Max elbow flexion",
        "Max elbow flexion",
        "deg",
        "higher",
        1,
        True,
    ),
}

ACTIONS: tuple[Action, ...] = (
    Action("drink_cup", "Drinking from a cup", "functional"),
    Action("reach_shelf", "Reaching to shelf", "functional"),
    Action("pick_up_cup", "Pick up a cup", "functional"),
    Action("comb_hair", "Comb hair", "functional"),
    Action("button_shirt", "Button up shirt", "functional"),
    Action("box_and_block", "Box and block test", "functional"),
    Action("shoulder_flexion", "Shoulder flexion", "rom"),
    Action("shoulder_abduction", "Shoulder abduction", "rom"),
    Action("elbow_flexion", "Elbow flexion", "rom"),
)

ACTIONS_BY_VALUE: dict[str, Action] = {action.value: action for action in ACTIONS}
FUNCTIONAL_METRICS_BY_KEY: dict[str, Metric] = {
    metric.key: metric for metric in FUNCTIONAL_METRICS
}


def action_order(value: str) -> int:
    return next(
        (index for index, action in enumerate(ACTIONS) if action.value == value),
        len(ACTIONS),
    )


def functional_metrics(keys: list[str]) -> list[Metric]:
    """The given functional metric keys as metrics, in catalogue order."""
    wanted = set(keys)
    return [metric for metric in FUNCTIONAL_METRICS if metric.key in wanted]


def metrics_for(action: Action, keys: list[str]) -> list[Metric]:
    if action.category == "rom":
        return [ROM_METRICS[action.value]]
    return functional_metrics(keys)
