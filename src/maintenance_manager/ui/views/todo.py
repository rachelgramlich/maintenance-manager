"""To-do list page: one-time tasks (electrician, plumber, DIY, ...) grouped by who does them."""

from __future__ import annotations

import html
from collections.abc import Callable
from datetime import date

import streamlit as st

from maintenance_manager.domain.display import display_task_name
from maintenance_manager.domain.todo import build_todo_list, group_todo_list
from maintenance_manager.domain.trades import TRADES
from maintenance_manager.models import BoardTask, CompletionStatus, Template, Urgency
from maintenance_manager.store.base import TaskStore
from maintenance_manager.ui.views.task_form import (
    AREAS,
    PRIORITIES,
    finalize_new_task,
    render_task_form,
)

DIY_OPTION = "DIY (no contractor)"


def _quick_add(store: TaskStore, on_change: Callable[[], None]) -> None:
    contractors = store.list_contractors()
    # Options are (trade, contractor_id, label): DIY, a whole trade, or one contractor.
    who: list[tuple[str, str | None, str]] = [("", None, DIY_OPTION)]
    who += [(trade, None, f"Any {trade.lower()} (no contractor yet)") for trade in TRADES]
    who += [
        ("", c.contractor_id, f"{c.name} · {c.trade}" if c.trade else c.name) for c in contractors
    ]
    who_labels = [label for _t, _c, label in who]
    with st.form("todo_quick_add", clear_on_submit=True, border=True):
        name = st.text_input(
            "New to-do", placeholder="e.g. Replace hallway light switch", key="todo_new_name"
        )
        c1, c2, c3 = st.columns(3)
        who_label = c1.selectbox(
            "Who", who_labels, help="Pick a trade now; add the actual contractor later."
        )
        area = c2.selectbox("Area", AREAS, index=len(AREAS) - 1)
        priority = c3.selectbox("Priority", PRIORITIES, index=1)
        notes = st.text_input("Details (optional)", placeholder="Which room, parts, links…")
        submitted = st.form_submit_button("Add to list", type="primary")
    if not submitted:
        return
    if not name.strip():
        st.warning("Give the to-do a name.")
        return
    draft = Template(
        task_id="",
        name=name.strip(),
        due_month=1,
        area=area,
        cadence="once",
        priority=priority,  # type: ignore[arg-type]
        instructions=notes,
        contractor_id=who[who_labels.index(who_label)][1],
        trade=who[who_labels.index(who_label)][0],
    )
    try:
        store.create_task(finalize_new_task(draft))
    except Exception as err:
        st.warning(f"Couldn't add the to-do: {err}")
        return
    on_change()
    st.rerun()


def _set_status(
    store: TaskStore,
    row: BoardTask,
    status: CompletionStatus,
    *,
    today: date,
    notes: str,
    on_change: Callable[[], None],
) -> None:
    try:
        store.upsert_completion(row.template.task_id, row.period, status, today, notes)
    except Exception as err:
        st.warning(str(err))
        return
    on_change()
    st.rerun()


def _render_item(
    store: TaskStore, row: BoardTask, today: date, on_change: Callable[[], None]
) -> None:
    t = row.template
    title = html.escape(display_task_name(t.name))
    meta = html.escape(f"{t.area} · {t.priority}")
    key = f"todo_{t.task_id}"
    if row.urgency in (Urgency.DONE, Urgency.WONT_DO):
        label = "Done" if row.urgency == Urgency.DONE else "Won't do"
        cols = st.columns([6, 1], vertical_alignment="center")
        cols[0].markdown(
            f'<div class="mw-todo-closed"><s>{title}</s> '
            f'<span class="mw-todo-meta">{label} · {meta}</span></div>',
            unsafe_allow_html=True,
        )
        if cols[1].button("Reopen", key=f"{key}_reopen"):
            _set_status(
                store,
                row,
                "in_progress",
                today=today,
                notes=row.completion_notes,
                on_change=on_change,
            )
        return

    with st.container(border=True):
        badge = " · In progress" if row.urgency == Urgency.IN_PROGRESS else ""
        st.markdown(
            f'<div class="mw-todo-item"><span class="mw-task-title">{title}</span> '
            f'<span class="mw-todo-meta">{meta}{badge}</span></div>',
            unsafe_allow_html=True,
        )
        if t.instructions:
            st.caption(t.instructions)
        notes = st.text_input(
            "Note",
            value=row.completion_notes,
            key=f"{key}_notes",
            placeholder="Note (optional)",
            label_visibility="collapsed",
        )
        b1, b2, b3 = st.columns(3)
        if row.urgency != Urgency.IN_PROGRESS and b1.button(
            "In progress", key=f"{key}_prog", use_container_width=True
        ):
            _set_status(store, row, "in_progress", today=today, notes=notes, on_change=on_change)
        if b2.button("Won't do", key=f"{key}_wont", use_container_width=True):
            _set_status(store, row, "wont_do", today=today, notes=notes, on_change=on_change)
        if b3.button("Done", key=f"{key}_done", type="primary", use_container_width=True):
            _set_status(store, row, "done", today=today, notes=notes, on_change=on_change)
        with st.expander("Edit"):
            if render_task_form(store, t):
                on_change()
                st.rerun()
            if t.notion_url:
                st.link_button("Open in Notion", t.notion_url)


def render_todo_page(store: TaskStore, today: date, on_change: Callable[[], None]) -> None:
    st.header("To-Do List")
    st.caption(
        "One-time jobs that don't repeat: things for the electrician, the plumber, or DIY. "
        "Done items drop off the list."
    )
    _quick_add(store, on_change)

    show_closed = st.toggle("Show done & won't do", key="mw_todo_show_closed")
    try:
        rows = build_todo_list(
            store.list_templates(), store.list_completions(), show_closed=show_closed
        )
        contractors = store.list_contractors(active_only=False)
    except Exception as exc:
        st.error(f"Could not load the to-do list: {exc}")
        return

    if not rows:
        st.success("Nothing on the list. Add a to-do above.")
        return
    for group, items in group_todo_list(rows, contractors):
        open_n = sum(1 for r in items if r.urgency not in (Urgency.DONE, Urgency.WONT_DO))
        st.subheader(f"{group} ({open_n})")
        for row in items:
            _render_item(store, row, today, on_change)
