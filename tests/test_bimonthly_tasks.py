"""Every-2-months (bimonthly) tasks: schedule, board, Notion mapping, and form helpers."""

from __future__ import annotations

from datetime import date

from maintenance_manager.domain.board import build_month_board
from maintenance_manager.domain.schedule import board_period_for_task, task_applies_to_board
from maintenance_manager.integrations.notion.mappers import (
    CADENCE_SELECT_LABELS,
    cadence_from_select,
    page_to_template,
)
from maintenance_manager.models import Completion, Template, Urgency
from maintenance_manager.ui.views.drawer import task_context_fields
from maintenance_manager.ui.views.task_form import bimonthly_months_label, finalize_new_task


def _bimonthly(start: int) -> Template:
    return Template(
        task_id="b", name="Clean dryer vent", due_month=start, area="Laundry", cadence="bimonthly"
    )


def test_bimonthly_task_shows_every_other_month_from_start() -> None:
    t = _bimonthly(1)
    months = [m for m in range(1, 13) if task_applies_to_board(t, 2027, m, [])]
    assert months == [1, 3, 5, 7, 9, 11]


def test_bimonthly_task_starting_in_an_even_month() -> None:
    t = _bimonthly(2)
    months = [m for m in range(1, 13) if task_applies_to_board(t, 2027, m, [])]
    assert months == [2, 4, 6, 8, 10, 12]


def test_bimonthly_period_is_the_board_month_and_never_overdue() -> None:
    t = _bimonthly(3)
    assert board_period_for_task(t, 2027, 5) == "2027-05"
    board = build_month_board([t], [], 2027, 5, date(2027, 5, 28))
    assert [r.urgency for r in board] == [Urgency.NORMAL]
    assert build_month_board([t], [], 2027, 4, date(2027, 4, 1)) == []


def test_bimonthly_done_in_one_month_does_not_close_the_next() -> None:
    t = _bimonthly(1)
    done = Completion("c", "b", "2027-01", "done", date(2027, 1, 10))
    assert build_month_board([t], [done], 2027, 1, date(2027, 1, 11))[0].urgency == Urgency.DONE
    assert build_month_board([t], [done], 2027, 3, date(2027, 3, 1))[0].urgency == Urgency.NORMAL


def test_notion_cadence_every_2_months_round_trips() -> None:
    assert CADENCE_SELECT_LABELS["bimonthly"] == "Every 2 months"
    assert cadence_from_select("Every 2 months") == "bimonthly"
    assert cadence_from_select("Bimonthly") == "bimonthly"
    page = {
        "id": "p",
        "properties": {
            "Task": {"type": "title", "title": [{"plain_text": "Clean dryer vent"}]},
            "Month #": {"type": "number", "number": 2},
            "Cadence": {"type": "select", "select": {"name": "Every 2 months"}},
        },
    }
    t = page_to_template(page)
    assert t.cadence == "bimonthly"
    assert t.due_month == 2


def test_form_helpers_for_bimonthly() -> None:
    assert bimonthly_months_label(11) == [
        "November",
        "January",
        "March",
        "May",
        "July",
        "September",
    ]
    t = finalize_new_task(_bimonthly(3))
    assert t.stable_key.endswith("|every 2 months from march")
    assert t.month_name == ""


def test_drawer_shows_start_month() -> None:
    fields = dict(task_context_fields(_bimonthly(3), "2027-05"))
    assert fields["Cadence"] == "Every 2 months (starts March)"
    assert "Month slot" not in fields
