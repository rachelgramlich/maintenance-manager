"""Things that used to be editable only in Notion: contractor trades, completion history,
reopening closed board cards, and inactive tasks."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from unittest.mock import MagicMock

import pytest

from maintenance_manager.config import Settings, get_settings
from maintenance_manager.domain.areas import AREAS, area_choices
from maintenance_manager.integrations.notion import client as nc
from maintenance_manager.models import Completion
from maintenance_manager.store.notion import NotionTaskStore
from maintenance_manager.ui.views.history import completions_for_task, history_row_label
from maintenance_manager.ui.views.task_form import with_current
from tests.fake_store import FakeTaskStore
from tests.ui.ui_source import apptest_assert_no_exception, apptest_start_app


def test_area_picker_is_the_notion_area_list() -> None:
    assert area_choices() == AREAS
    assert len(AREAS) == 9


def test_unknown_area_is_kept_so_saving_never_drops_it() -> None:
    assert area_choices("Garage")[-1] == "Garage"
    assert area_choices("Pest") == AREAS
    assert with_current(AREAS, "Garage")[-1] == "Garage"
    assert with_current(AREAS, "HVAC") == AREAS


def test_completions_for_task_newest_first_and_label() -> None:
    rows = [
        Completion("a", "t1", "2025-04", "done", date(2025, 4, 2)),
        Completion("b", "t2", "2026-04", "done", date(2026, 4, 2)),
        Completion("c", "t1", "2026-04", "wont_do", None),
    ]
    got = completions_for_task(rows, "t1")
    assert [c.completion_id for c in got] == ["c", "a"]
    assert history_row_label(got[1]) == "Apr 2025 · Done · Apr 2, 2025"


def test_fake_store_delete_completion(fake_store: FakeTaskStore) -> None:
    assert fake_store.delete_completion("gfci-april", "2026-04") is True
    assert fake_store.delete_completion("gfci-april", "2026-04") is False
    assert not fake_store.list_completions()


@pytest.fixture
def notion_settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("NOTION_API_KEY", "secret_test")
    monkeypatch.setenv("TASKS_DS_ID", "tasks-ds")
    monkeypatch.setenv("CONTRACTORS_DS_ID", "ctr-ds")
    monkeypatch.setenv("COMPLETIONS_DS_ID", "cmp-ds")
    get_settings.cache_clear()
    yield get_settings()
    get_settings.cache_clear()


def test_notion_delete_completion_moves_page_to_trash(
    notion_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    page = {
        "id": "cmp-page",
        "properties": {
            "Task": {"type": "relation", "relation": [{"id": "task-1"}]},
            "Period": {"type": "rich_text", "rich_text": [{"plain_text": "2026-04"}]},
        },
    }
    mock_client = MagicMock()
    monkeypatch.setattr(nc, "make_client", lambda _key: mock_client)
    monkeypatch.setattr(nc, "paginate_data_source", lambda _c, _ds: [page])
    store = NotionTaskStore(notion_settings)

    assert store.delete_completion("task-1", "2026-04") is True
    mock_client.pages.update.assert_called_once_with(page_id="cmp-page", in_trash=True)
    assert store.delete_completion("task-1", "2026-05") is False


def test_drawer_history_edits_and_deletes_a_completion(fake_store: FakeTaskStore) -> None:
    at = apptest_start_app(timeout=120)
    next(b for b in at.button if b.label == "Details").click().run(timeout=120)
    tid, period = at.session_state.drawer_task
    fake_store.upsert_completion(tid, period, "in_progress", date(2026, 12, 1), "")
    at.run(timeout=120)
    apptest_assert_no_exception(at, context="drawer history")

    key = f"hist_{tid}_{period}"
    at.selectbox(key=f"{key}_status").select("done").run(timeout=120)
    at.date_input(key=f"{key}_date").set_value(date(2026, 12, 3)).run(timeout=120)
    at.text_input(key=f"{key}_notes").input("Used the spare filter").run(timeout=120)
    at.button(key=f"{key}_save").click().run(timeout=120)
    apptest_assert_no_exception(at, context="history save")
    row = next(c for c in fake_store.completions if c.task_id == tid and c.period == period)
    assert (row.status, row.completed_on, row.notes) == (
        "done",
        date(2026, 12, 3),
        "Used the spare filter",
    )


def test_closed_board_card_can_be_reopened(fake_store: FakeTaskStore) -> None:
    at = apptest_start_app(timeout=120)
    done_key = next(
        b.key for b in at.button if b.label == "Done" and "hvac-filter-monthly" in b.key
    )
    _, tid, period = done_key.split("_", 2)
    at.button(key=done_key).click().run(timeout=120)
    assert any(c.task_id == tid and c.period == period for c in fake_store.completions)

    next(t for t in at.toggle if t.label == "Show done & won't do").set_value(True).run(timeout=120)
    at.button(key=f"reopen_{tid}_{period}").click().run(timeout=120)
    apptest_assert_no_exception(at, context="reopen")
    assert not any(c.task_id == tid and c.period == period for c in fake_store.completions)


def test_inactive_task_can_be_reactivated(fake_store: FakeTaskStore) -> None:
    fake_store.templates[0] = replace(fake_store.templates[0], active=False)
    tid = fake_store.templates[0].task_id
    at = apptest_start_app(timeout=120)
    next(b for b in at.button if "Add task" in (b.label or "")).click().run(timeout=120)
    apptest_assert_no_exception(at, context="add task page")
    assert any("Inactive Tasks" in (s.value or "") for s in at.subheader)

    at.button(key=f"reactivate_{tid}").click().run(timeout=120)
    apptest_assert_no_exception(at, context="reactivate")
    assert fake_store.templates[0].active is True


def test_contractor_area_is_kept_on_save(fake_store: FakeTaskStore) -> None:
    from maintenance_manager.models import Contractor

    fake_store.contractors = [Contractor("c1", "Bug Busters", "Pest")]
    at = apptest_start_app(timeout=120)
    next(b for b in at.button if "Manage contractors" in (b.label or "")).click().run(timeout=120)
    apptest_assert_no_exception(at, context="contractors page")
    assert at.selectbox(key="ctr_area_c1").value == "Pest"
    at.selectbox(key="ctr_area_c1").select("Plumbing")
    at.button(key="ctr_save_c1").click().run(timeout=120)
    assert fake_store.contractors[0].area == "Plumbing"


def test_contractor_area_round_trips_through_notion() -> None:
    from maintenance_manager.integrations.notion.mappers import page_to_contractor

    page = {
        "id": "c1",
        "properties": {
            "Name": {"type": "title", "title": [{"plain_text": "Lyons"}]},
            "Area": {"type": "select", "select": {"name": "Plumbing"}},
        },
    }
    assert page_to_contractor(page).area == "Plumbing"


def test_todo_groups_by_area_other_last() -> None:
    from maintenance_manager.domain.todo import group_todo_list
    from maintenance_manager.models import BoardTask, Template, Urgency

    def row(name: str, area: str) -> BoardTask:
        t = Template(task_id=name, name=name, due_month=1, area=area, cadence="once")
        return BoardTask(t, "once", Urgency.NORMAL, None, "")

    rows = [row("a", "Plumbing"), row("b", "Other"), row("c", "Electrical"), row("d", "Plumbing")]
    groups = group_todo_list(rows)
    assert [g for g, _ in groups] == ["Electrical", "Plumbing", "Other"]
    assert [r.template.name for r in groups[1][1]] == ["a", "d"]


def test_todo_quick_add_saves_area_and_optional_contractor(fake_store: FakeTaskStore) -> None:
    at = apptest_start_app(timeout=120)
    next(b for b in at.button if "To-do list" in (b.label or "")).click().run(timeout=120)
    at.text_input(key="todo_new_name").input("Rewire garage")
    next(s for s in at.selectbox if s.label == "Area").select("Electrical")
    next(b for b in at.button if b.label == "Add to list").click().run(timeout=120)
    apptest_assert_no_exception(at, context="quick add area")
    new = next(t for t in fake_store.templates if t.name == "Rewire garage")
    assert (new.area, new.contractor_id) == ("Electrical", None)
    assert any("Electrical" in (s.value or "") for s in at.subheader)


def test_diy_round_trips_and_clears_when_a_contractor_is_set() -> None:
    from maintenance_manager.integrations.notion.mappers import page_to_template
    from maintenance_manager.models import Template
    from maintenance_manager.store.notion import _task_props

    page = {
        "id": "t1",
        "properties": {
            "Task": {"type": "title", "title": [{"plain_text": "Patch wall"}]},
            "DIY": {"type": "checkbox", "checkbox": True},
        },
    }
    assert page_to_template(page).diy is True
    base = Template(task_id="t1", name="Patch wall", due_month=1, area="Other", diy=True)
    assert _task_props(base)["DIY"] == {"checkbox": True}
    assert _task_props(replace(base, contractor_id="c1"))["DIY"] == {"checkbox": False}


def test_todo_quick_add_diy_shows_as_diy(fake_store: FakeTaskStore) -> None:
    at = apptest_start_app(timeout=120)
    next(b for b in at.button if "To-do list" in (b.label or "")).click().run(timeout=120)
    at.text_input(key="todo_new_name").input("Patch drywall")
    next(s for s in at.selectbox if s.label == "Contractor").select("DIY")
    next(b for b in at.button if b.label == "Add to list").click().run(timeout=120)
    apptest_assert_no_exception(at, context="quick add diy")
    new = next(t for t in fake_store.templates if t.name == "Patch drywall")
    assert (new.diy, new.contractor_id) == (True, None)
    assert any("DIY" in (m.value or "") for m in at.markdown)


def test_task_form_can_mark_diy(fake_store: FakeTaskStore) -> None:
    at = apptest_start_app(timeout=120)
    next(b for b in at.button if b.label == "Details").click().run(timeout=120)
    next(t for t in at.toggle if t.label == "Edit mode").set_value(True).run(timeout=120)
    tid = at.session_state.drawer_task[0]
    at.selectbox(key=f"task_{tid}_contractor").select("DIY").run(timeout=120)
    at.button(key=f"task_{tid}_save").click().run(timeout=120)
    apptest_assert_no_exception(at, context="diy save")
    t = next(t for t in fake_store.templates if t.task_id == tid)
    assert (t.diy, t.contractor_id) == (True, None)
