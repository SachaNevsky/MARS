# packages/api/app/reports/rules.py

"""Rules for a valid export request, matching the checks on the export page."""

from app.reports.catalogue import ACTIONS_BY_VALUE, FUNCTIONAL_METRICS_BY_KEY
from shared.schemas import ExportRequest


def export_problems(
    request: ExportRequest, recorded_affected_side: str | None
) -> list[str]:
    """Readable reasons the request cannot be exported; empty when it can."""
    problems: list[str] = []

    if request.audience == "patient":
        problems.append("Patient exports are not available yet.")

    scope = request.scope
    if request.audience == "session" and scope.kind != "visit":
        problems.append("Session notes cover one visit. Choose a single visit.")
    if scope.kind == "range" and scope.date_from > scope.date_to:
        problems.append("The start date must be on or before the end date.")

    if not request.actions:
        problems.append("Select at least one action.")
    values = [a.action for a in request.actions]
    if len(set(values)) != len(values):
        problems.append("Each action can only be selected once.")

    for selected in request.actions:
        action = ACTIONS_BY_VALUE.get(selected.action)
        if action is None:
            problems.append(f"Unknown action: {selected.action}.")
            continue
        if action.category == "rom":
            if selected.metrics:
                problems.append(
                    f"{action.name} has one fixed metric, so no metrics can be chosen."
                )
            continue
        if not selected.metrics:
            problems.append(f"Select at least one metric for {action.name}.")
        unknown = [m for m in selected.metrics if m not in FUNCTIONAL_METRICS_BY_KEY]
        if unknown:
            problems.append(f"Unknown metric for {action.name}: {', '.join(unknown)}.")

    if request.include_percent_unaffected and not request.include_unaffected:
        problems.append("% of unaffected side needs the unaffected arm to be included.")

    if request.affected_side is None and recorded_affected_side is None:
        problems.append(
            "The patient's affected side is not recorded. Choose left or right."
        )

    return problems
