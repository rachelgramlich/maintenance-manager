"""Completion history and inactive tasks: the rows that used to be editable only in Notion."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import date

import streamlit as st

from maintenance_manager.domain.display import display_task_name
from maintenance_manager.domain.schedule import COMPLETION_STATUS_LABELS, period_short_label
from maintenance_manager.models import Completion, CompletionStatus, Template
from maintenance_manager.store.base import TaskStore
from maintenance_manager.ui.views.task_form import render_task_form

STATUSES: list[CompletionStatus] = ["done", "in_progress", "wont_do"]


def completions_for_task(completions: list[Completion], task_id: str) -> list[Completion]:
    """A task's completion rows, newest period first."""
    rows = [c for c in completions if c.task_id == task_id]
    return sorted(rows, key=lambda c: (c.period, c.completed_on or date.min), reverse=True)


def history_row_label(row: Completion) -> str:
    status = COMPLETION_STATUS_LABELS.get(row.status, row.status)
    when = f" · {row.completed_on:%b %-d, %Y}" if row.completed_on else ""
    return f"{period_short_label(row.period)} · {status}{when}"


def render_completion_history(
    store: TaskStore, template: Template, on_change: Callable[[], None]
) -> None:
    """List every completion for the task; each one can be edited or removed."""
    try:
        rows = completions_for_task(store.list_completions(), template.task_id)
    except Exception as err:
        st.warning(f"Couldn't load completion history: {err}")
        return
    if not rows:
        st.caption("No completions yet.")
        return
    for row in rows:
        key = f"hist_{template.task_id}_{row.period}"
        with st.expander(history_row_label(row)):
            status = st.selectbox(
                "Status",
                STATUSES,
                index=STATUSES.index(row.status) if row.status in STATUSES else 0,
                format_func=lambda s: COMPLETION_STATUS_LABELS.get(s, s),
                key=f"{key}_status",
            )
            completed_on = st.date_input(
                "Completed on",
                value=row.completed_on,
                format="MM/DD/YYYY",
                key=f"{key}_date",
            )
            notes = st.text_input("Notes", value=row.notes, key=f"{key}_notes")
            save_col, delete_col = st.columns(2)
            if save_col.button("Save", key=f"{key}_save", type="primary", use_container_width=True):
                try:
                    store.upsert_completion(
                        template.task_id,
                        row.period,
                        status,
                        completed_on if isinstance(completed_on, date) else None,
                        notes,
                    )
                except Exception as err:
                    st.warning(f"Couldn't save: {err}")
                    return
                on_change()
                st.rerun()
            if delete_col.button(
                "Delete",
                key=f"{key}_delete",
                use_container_width=True,
                help="Removes this completion, so the task is open again for that month.",
            ):
                try:
                    store.delete_completion(template.task_id, row.period)
                except Exception as err:
                    st.warning(f"Couldn't delete: {err}")
                    return
                on_change()
                st.rerun()


def inactive_templates(store: TaskStore) -> list[Template]:
    return sorted(
        (t for t in store.list_templates_all() if not t.active),
        key=lambda t: display_task_name(t.name).lower(),
    )


def render_inactive_tasks(store: TaskStore, on_change: Callable[[], None]) -> None:
    """Tasks switched off (Active unticked) disappear from the board; bring them back here."""
    st.subheader("Inactive Tasks")
    st.caption("Tasks you switched off. They stay in Notion and can be turned back on here.")
    try:
        rows = inactive_templates(store)
    except Exception as err:
        st.warning(f"Couldn't load inactive tasks: {err}")
        return
    if not rows:
        st.caption("No inactive tasks.")
        return
    for t in rows:
        with st.container(border=True, key=f"mw_inactive_{t.task_id}"):
            name_col, btn_col = st.columns([4, 1], vertical_alignment="center")
            name_col.markdown(f"**{display_task_name(t.name)}**  \n:gray[{t.area} · {t.cadence}]")
            if btn_col.button("Reactivate", key=f"reactivate_{t.task_id}"):
                try:
                    store.update_task(replace(t, active=True))
                except Exception as err:
                    st.warning(f"Couldn't reactivate: {err}")
                    return
                on_change()
                st.rerun()
            with st.expander("Edit"):
                if render_task_form(store, t):
                    on_change()
                    st.rerun()
