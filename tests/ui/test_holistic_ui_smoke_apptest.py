"""Holistic headless smoke: app load and primary shell (CI-safe, in-memory fake store)."""

from __future__ import annotations

import importlib.util

import pytest

from tests.ui.ui_source import (
    APP_PATH,
    apptest_assert_no_exception,
    apptest_start_app,
)

pytestmark = pytest.mark.holistic_ui_smoke


def test_app_py_imports_without_module_level_error() -> None:
    """Streamlit Cloud loads ``app.py`` as the main module — no ImportError at import time."""
    spec = importlib.util.spec_from_file_location("mw_app_smoke_import", APP_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert callable(module.main)


def test_holistic_first_run_renders_board_shell() -> None:
    """Cold open: hero, metrics, Refresh, and at least one open task card."""
    at = apptest_start_app(timeout=120)
    apptest_assert_no_exception(at, context="board shell")

    markdown_blob = " ".join(m.value or "" for m in at.markdown)
    assert "mw-hero" in markdown_blob, "Main hero must show the month title"
    assert "Maintenance Manager" in markdown_blob
    assert "mw-board-month" in markdown_blob, "Month subheader must render in main hero"
    assert "mw-card-meta-badges" in markdown_blob, (
        "Open task cards must render priority/overdue on the meta row"
    )

    refresh_buttons = [b for b in at.button if b.label == "Refresh"]
    assert refresh_buttons, "Sidebar Refresh button missing"

    done_buttons = [b for b in at.button if b.label == "Done"]
    assert done_buttons, "Expected at least one open task with a Done button"

    assert "mw-task-title" in markdown_blob, "Task cards must expose mw-task-title"
    assert "mw-meta-row" not in markdown_blob, "Board cards must not render subheader meta row"
    assert "Period 20" not in markdown_blob, (
        "Period detail belongs in the drawer, not on card faces"
    )
    assert "HVAC filter" in markdown_blob or "Electrical" in markdown_blob, (
        "Expected seeded task name text on open cards"
    )
    assert "Data source:" not in markdown_blob, "Store mode label must not appear on the board"

    details_buttons = [b for b in at.button if b.label == "Details"]
    assert details_buttons, "Expected Details button on an open task card"
    details_buttons[0].click().run(timeout=120)
    apptest_assert_no_exception(at, context="details drawer open")

    drawer_blob = " ".join(m.value or "" for m in at.markdown)
    assert "mw-drawer-fields" in drawer_blob, "Drawer must render task context field grid"
    assert "Task details" in drawer_blob
    assert "Area" in drawer_blob, "Drawer should label area when Details is opened"
    assert "HVAC" in drawer_blob, "Drawer should show task area value"

    app_src = (APP_PATH.parent / "app.py").read_text(encoding="utf-8")
    feedback_src = (APP_PATH.parent / "components" / "feedback.py").read_text(encoding="utf-8")
    assert "render_feedback_controls" in app_src
    assert "Send feedback" in feedback_src

    settings_btn = [b for b in at.button if "Settings" in (b.label or "")]
    assert settings_btn, "Settings nav button should be enabled"
    settings_btn[0].click().run(timeout=120)
    apptest_assert_no_exception(at, context="settings page")
    settings_blob = " ".join(m.value or "" for m in at.markdown) + " ".join(
        i.label or "" for i in at.text_input
    )
    assert "Timezone" in settings_blob


def test_add_task_page_creates_task_and_opens_it_on_board() -> None:
    at = apptest_start_app(timeout=120)
    add_btn = [b for b in at.button if "Add task" in (b.label or "")]
    assert add_btn, "Sidebar Add task button missing"
    add_btn[0].click().run(timeout=120)
    apptest_assert_no_exception(at, context="add task page")

    at.text_input(key="task_new_name").input("Clean gutters").run(timeout=120)
    at.selectbox(key="task_new_area").select("Exterior").run(timeout=120)
    at.selectbox(key="task_new_due_month").select(11).run(timeout=120)
    at.button(key="task_new_save").click().run(timeout=120)
    apptest_assert_no_exception(at, context="add task save")

    assert at.session_state.page == "board"
    assert at.session_state.mw_board_month == 11
    blob = " ".join(m.value or "" for m in at.markdown)
    assert "Clean gutters" in blob, "New task should open in the details drawer"


def test_add_task_requires_a_name() -> None:
    at = apptest_start_app(timeout=120)
    next(b for b in at.button if "Add task" in (b.label or "")).click().run(timeout=120)
    at.button(key="task_new_save").click().run(timeout=120)
    apptest_assert_no_exception(at, context="add task empty name")
    assert any("name is required" in (w.value or "") for w in at.warning)
    assert at.session_state.page == "add_task"


def test_edit_mode_saves_and_refreshes_board() -> None:
    at = apptest_start_app(timeout=120)
    next(b for b in at.button if b.label == "Details").click().run(timeout=120)
    next(t for t in at.toggle if t.label == "Edit mode").set_value(True).run(timeout=120)
    apptest_assert_no_exception(at, context="edit mode")

    tid = at.session_state.drawer_task[0]
    at.text_input(key=f"task_{tid}_name").input("Renamed task").run(timeout=120)
    at.button(key=f"task_{tid}_save").click().run(timeout=120)
    apptest_assert_no_exception(at, context="edit save")

    assert at.session_state.drawer_edit is False
    blob = " ".join(m.value or "" for m in at.markdown)
    assert "Renamed task" in blob, "Board/drawer should show the edited name after save"


def test_todo_list_quick_add_and_mark_done() -> None:
    at = apptest_start_app(timeout=120)
    board_blob = " ".join(m.value or "" for m in at.markdown)
    assert "Replace hallway light switch" not in board_blob, (
        "One-time tasks must stay off the monthly board"
    )

    next(b for b in at.button if "To-do list" in (b.label or "")).click().run(timeout=120)
    apptest_assert_no_exception(at, context="to-do page")
    blob = " ".join(m.value or "" for m in at.markdown)
    assert "Replace hallway light switch" in blob
    assert any("Electrical" in (s.value or "") for s in at.subheader)

    at.text_input(key="todo_new_name").input("Fix dripping kitchen faucet")
    next(b for b in at.button if b.label == "Add to list").click().run(timeout=120)
    apptest_assert_no_exception(at, context="to-do quick add")
    blob = " ".join(m.value or "" for m in at.markdown)
    assert "Fix dripping kitchen faucet" in blob

    at.button(key="todo_todo-light-switch_done").click().run(timeout=120)
    apptest_assert_no_exception(at, context="to-do done")
    blob = " ".join(m.value or "" for m in at.markdown)
    assert "Replace hallway light switch" not in blob, "Done to-dos drop off the list"

    next(t for t in at.toggle if "Show done" in t.label).set_value(True).run(timeout=120)
    blob = " ".join(m.value or "" for m in at.markdown)
    assert "<s>Replace hallway light switch</s>" in blob
