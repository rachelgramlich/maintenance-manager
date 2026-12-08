"""One-time to-do list: tasks with ``cadence="once"``, grouped by who does them."""

from __future__ import annotations

from maintenance_manager.domain import schedule
from maintenance_manager.domain.board import PRIORITY_ORDER
from maintenance_manager.models import (
    ONE_TIME_PERIOD,
    BoardTask,
    Completion,
    Template,
    Urgency,
)

OTHER_GROUP = "Other"


def todo_group_label(template: Template) -> str:
    """The item's Area (shared with contractors); blank groups under Other."""
    return template.area or OTHER_GROUP


def build_todo_list(
    templates: list[Template],
    completions: list[Completion],
    *,
    show_closed: bool = False,
) -> list[BoardTask]:
    """Active one-time tasks with their status; done / won't do hidden unless ``show_closed``."""
    rows: list[BoardTask] = []
    for template in templates:
        if not template.active or template.cadence != "once":
            continue
        row = schedule.completion_for_period(completions, template.task_id, ONE_TIME_PERIOD)
        if row and schedule.is_terminal_status(row.status):
            urgency = Urgency.DONE if row.status == "done" else Urgency.WONT_DO
        elif row and row.status == "in_progress":
            urgency = Urgency.IN_PROGRESS
        else:
            urgency = Urgency.NORMAL
        if not show_closed and urgency in (Urgency.DONE, Urgency.WONT_DO):
            continue
        rows.append(
            BoardTask(
                template=template,
                period=ONE_TIME_PERIOD,
                urgency=urgency,
                last_done_on=row.completed_on if row and row.status == "done" else None,
                last_done_notes=row.notes if row and row.status == "done" else "",
                completion_notes=row.notes if row else "",
            )
        )
    order = {Urgency.IN_PROGRESS: 0, Urgency.NORMAL: 1, Urgency.DONE: 2, Urgency.WONT_DO: 3}
    rows.sort(
        key=lambda r: (
            order.get(r.urgency, 1),
            PRIORITY_ORDER.get(r.template.priority, 1),
            r.template.name.lower(),
        )
    )
    return rows


def group_todo_list(rows: list[BoardTask]) -> list[tuple[str, list[BoardTask]]]:
    """Group rows by Area, A→Z with Other last."""
    groups: dict[str, list[BoardTask]] = {}
    for row in rows:
        groups.setdefault(todo_group_label(row.template), []).append(row)
    return sorted(groups.items(), key=lambda kv: (kv[0] == OTHER_GROUP, kv[0].lower()))
