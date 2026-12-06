"""One-time (to-do list) tasks: domain, Notion mapping, and form helpers."""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock

import pytest

from maintenance_manager.config import Settings, get_settings
from maintenance_manager.domain.board import build_month_board
from maintenance_manager.domain.schedule import completion_page_title, task_applies_to_board
from maintenance_manager.domain.todo import DIY_GROUP, build_todo_list, group_todo_list
from maintenance_manager.integrations.notion import client as nc
from maintenance_manager.integrations.notion.mappers import page_to_template
from maintenance_manager.models import ONE_TIME_PERIOD, Completion, Contractor, Template, Urgency
from maintenance_manager.store.notion import NotionTaskStore
from maintenance_manager.ui.views.task_form import finalize_new_task


def _once(task_id: str, *, contractor_id: str | None = None, priority: str = "Medium") -> Template:
    return Template(
        task_id=task_id,
        name=f"Todo {task_id}",
        due_month=1,
        area="Other",
        cadence="once",
        priority=priority,  # type: ignore[arg-type]
        contractor_id=contractor_id,
    )


def _done(task_id: str, status: str = "done") -> Completion:
    return Completion(
        completion_id=f"c-{task_id}",
        task_id=task_id,
        period=ONE_TIME_PERIOD,
        status=status,  # type: ignore[arg-type]
        completed_on=date(2026, 12, 6),
    )


def test_one_time_tasks_never_appear_on_the_monthly_board() -> None:
    t = _once("a")
    assert not any(task_applies_to_board(t, 2026, m, []) for m in range(1, 13))
    assert build_month_board([t], [], 2026, 1, date(2026, 1, 15)) == []


def test_todo_list_hides_done_and_wont_do_unless_asked() -> None:
    templates = [_once("open"), _once("done"), _once("skip"), _once("prog")]
    completions = [_done("done"), _done("skip", "wont_do"), _done("prog", "in_progress")]
    rows = build_todo_list(templates, completions)
    assert [r.template.task_id for r in rows] == ["prog", "open"]
    assert rows[0].urgency == Urgency.IN_PROGRESS

    all_rows = build_todo_list(templates, completions, show_closed=True)
    by_id = {r.template.task_id: r.urgency for r in all_rows}
    assert by_id == {
        "prog": Urgency.IN_PROGRESS,
        "open": Urgency.NORMAL,
        "done": Urgency.DONE,
        "skip": Urgency.WONT_DO,
    }


def test_todo_list_ignores_recurring_and_inactive_tasks() -> None:
    recurring = Template(task_id="r", name="Filter", due_month=1, area="HVAC", cadence="monthly")
    inactive = Template(
        task_id="i", name="Old", due_month=1, area="Other", cadence="once", active=False
    )
    assert build_todo_list([recurring, inactive], []) == []


def test_todo_groups_by_contractor_trade_with_diy_last() -> None:
    contractors = [
        Contractor(contractor_id="e1", name="Sparks Co", trade="Electrician"),
        Contractor(contractor_id="p1", name="Joe", trade="Plumber"),
        Contractor(contractor_id="g1", name="Handy Hank", trade="General"),
    ]
    rows = build_todo_list(
        [
            _once("diy"),
            _once("e", contractor_id="e1"),
            _once("p", contractor_id="p1"),
            _once("g", contractor_id="g1"),
        ],
        [],
    )
    groups = group_todo_list(rows, contractors)
    assert [g for g, _ in groups] == ["Electrician", "Handy Hank", "Plumber", DIY_GROUP]


def test_notion_cadence_one_time_round_trips() -> None:
    page = {
        "id": "p",
        "properties": {
            "Task": {"type": "title", "title": [{"plain_text": "Fix outlet"}]},
            "Month #": {"type": "number", "number": 1},
            "Cadence": {"type": "select", "select": {"name": "One-time"}},
        },
    }
    assert page_to_template(page).cadence == "once"


def test_finalize_one_time_task_stable_key_and_completion_title() -> None:
    t = finalize_new_task(_once("x"))
    assert t.stable_key == "todo x|other|once"
    assert t.period_key(2026) == ONE_TIME_PERIOD
    assert completion_page_title(task_name="Fix outlet", period="once", status="done") == (
        "Done · Fix outlet · One-time"
    )


@pytest.fixture
def notion_settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("NOTION_API_KEY", "secret_test")
    monkeypatch.setenv("TASKS_DS_ID", "tasks-ds")
    monkeypatch.setenv("CONTRACTORS_DS_ID", "ctr-ds")
    monkeypatch.setenv("COMPLETIONS_DS_ID", "cmp-ds")
    get_settings.cache_clear()
    yield get_settings()
    get_settings.cache_clear()


def test_notion_store_writes_one_time_cadence(
    notion_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict = {}

    def fake_create(*, parent: dict, properties: dict) -> dict:
        captured["properties"] = properties
        return {"id": "new", "properties": {}}

    mock_client = MagicMock()
    mock_client.pages.create.side_effect = fake_create
    monkeypatch.setattr(nc, "make_client", lambda _key: mock_client)

    NotionTaskStore(notion_settings).create_task(finalize_new_task(_once("x")))
    assert captured["properties"]["Cadence"] == {"select": {"name": "One-time"}}
    assert "Month" not in captured["properties"]
