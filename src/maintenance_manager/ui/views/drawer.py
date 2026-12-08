from __future__ import annotations

import html
from collections.abc import Callable

import streamlit as st

from maintenance_manager.domain.display import display_task_name
from maintenance_manager.domain.schedule import MONTH_LABELS, period_full_month_year_label
from maintenance_manager.models import BoardTask, Template, Urgency
from maintenance_manager.store.base import TaskStore
from maintenance_manager.ui.views.history import render_completion_history
from maintenance_manager.ui.views.task_form import render_task_form


def task_context_fields(template: Template, period: str) -> list[tuple[str, str]]:
    """Labeled task metadata shown in the drawer view (not on board cards)."""
    fields: list[tuple[str, str]] = [
        ("Area", template.area or "—"),
        ("Type", template.task_type or "—"),
        ("Effort", template.effort or "—"),
        ("Priority", template.priority or "—"),
        ("Season", template.season or "—"),
    ]
    if template.cadence != "once":
        if template.cadence != "bimonthly":
            fields.append(("Month slot", template.month_name or str(template.due_month)))
        fields.append(("Period", period))
    cadence_label = {"monthly": "Monthly", "once": "One-time"}.get(template.cadence, "Annual")
    if template.cadence == "bimonthly":
        start = MONTH_LABELS.get(template.due_month, str(template.due_month))
        cadence_label = f"Every 2 months (starts {start})"
    fields.append(("Cadence", cadence_label))
    return fields


def format_drawer_task_meta(template: Template, period: str) -> str:
    """Compact meta line (legacy helper for tests and quick scans)."""
    return " · ".join(f"{label}: {value}" for label, value in task_context_fields(template, period))


def _status_badge_html(urgency: Urgency, *, period: str | None = None) -> str:
    if urgency == Urgency.OVERDUE:
        if period:
            text = f"Overdue: {period_full_month_year_label(period)}"
        else:
            text = "Overdue"
        return f'<span class="mw-badge mw-badge-overdue">{text}</span>'
    if urgency == Urgency.IN_PROGRESS:
        return '<span class="mw-badge mw-badge-progress">In progress</span>'
    if urgency == Urgency.DONE:
        return '<span class="mw-badge mw-badge-done">Done</span>'
    if urgency == Urgency.WONT_DO:
        return '<span class="mw-badge mw-badge-wont">Won\'t do</span>'
    return '<span class="mw-badge mw-badge-open">Open</span>'


def _section_title(label: str, *, first: bool = False) -> None:
    extra = " mw-drawer-section-title--first" if first else ""
    st.markdown(
        f'<p class="mw-drawer-section-title{extra}"><strong>{label}</strong></p>',
        unsafe_allow_html=True,
    )


def _render_task_context(template: Template, period: str) -> None:
    rows = task_context_fields(template, period)
    parts = [
        '<div class="mw-drawer-fields">',
    ]
    for label, value in rows:
        safe_label = html.escape(label)
        safe_value = html.escape(value)
        parts.append(
            f'<div class="mw-drawer-field">'
            f'<span class="mw-drawer-field-label">{safe_label}</span>'
            f'<span class="mw-drawer-field-value">{safe_value}</span>'
            f"</div>"
        )
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


def _empty_value() -> None:
    st.markdown('<p class="mw-drawer-empty">—</p>', unsafe_allow_html=True)


def render_drawer(
    row: BoardTask,
    store: TaskStore,
    *,
    editing: bool,
    on_change: Callable[[], None] = lambda: None,
) -> Template | None:
    """Render the details drawer. Returns the saved template when an edit was saved."""
    t = row.template
    title = html.escape(display_task_name(t.name))
    badge = _status_badge_html(row.urgency, period=row.period)
    st.markdown(
        f'<div class="mw-drawer-header"><h3 class="mw-drawer-task-title">{title}</h3>{badge}</div>',
        unsafe_allow_html=True,
    )

    if editing:
        _section_title("Edit task", first=True)
        saved = render_task_form(store, t)
        if t.notion_url:
            st.link_button("Open in Notion", t.notion_url)
        return saved

    _section_title("Task details", first=True)
    _render_task_context(t, row.period)

    if t.notion_url:
        st.link_button("Open in Notion", t.notion_url)

    _section_title("Instructions")
    if t.instructions:
        st.write(t.instructions)
    else:
        _empty_value()

    contractor = store.get_contractor(t.contractor_id) if t.contractor_id else None
    _section_title("Contractor")
    if contractor:
        st.write(f"**{contractor.name}** · {contractor.area or '—'}")
        if contractor.phone:
            st.markdown(f"Phone: [{contractor.phone}](tel:{contractor.phone})")
        else:
            st.caption("Phone: —")
        if contractor.email:
            st.markdown(f"Email: [{contractor.email}](mailto:{contractor.email})")
        else:
            st.caption("Email: —")
    elif t.diy:
        st.write("**DIY**")
    else:
        _empty_value()

    if st.button("Manage contractors", key=f"mwc_{t.task_id}"):
        st.session_state.page = "contractors"
        st.rerun()

    _section_title("Last done")
    if row.last_done_on:
        st.write(
            f"{row.last_done_on.isoformat()}"
            + (f" — {row.last_done_notes}" if row.last_done_notes else "")
        )
    else:
        _empty_value()

    _section_title("Completion history")
    render_completion_history(store, t, on_change)
    return None
