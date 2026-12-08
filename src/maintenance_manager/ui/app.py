"""Maintenance Manager — monthly checklist (mockup C v4)."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

import streamlit as st

from maintenance_manager.config import Settings, get_settings
from maintenance_manager.domain.board import build_month_board
from maintenance_manager.domain.display import display_task_name
from maintenance_manager.domain.schedule import board_period_for_task, period_full_month_year_label
from maintenance_manager.models import BoardTask, Priority, Template, Urgency
from maintenance_manager.store.factory import get_store
from maintenance_manager.ui.access_gate import enforce_access_gate
from maintenance_manager.ui.components.feedback import render_feedback_controls
from maintenance_manager.ui.session_log import (
    BoardSessionTrace,
    build_session_log,
    latest_session_log_path,
    write_session_log,
)
from maintenance_manager.ui.styles import inject_app_styles
from maintenance_manager.ui.views.contractors import render_contractors_admin
from maintenance_manager.ui.views.drawer import render_drawer
from maintenance_manager.ui.views.history import render_inactive_tasks
from maintenance_manager.ui.views.settings import render_settings_page
from maintenance_manager.ui.views.task_form import render_task_form
from maintenance_manager.ui.views.todo import render_todo_page


def today_in_tz() -> date:
    tz = ZoneInfo(get_settings().timezone)
    return datetime.now(tz).date()


def urgency_class(urgency: Urgency) -> str:
    return {
        Urgency.OVERDUE: "mw-task mw-overdue",
        Urgency.IN_PROGRESS: "mw-task mw-in-progress",
        Urgency.NORMAL: "mw-task",
        Urgency.DONE: "mw-task mw-done",
        Urgency.WONT_DO: "mw-task mw-wont",
    }[urgency]


def urgency_badge(urgency: Urgency, *, period: str | None = None) -> str:
    if urgency == Urgency.OVERDUE:
        if period:
            month_label = period_full_month_year_label(period)
            text = f"Overdue: {month_label}"
        else:
            text = "Overdue"
        return f'<span class="mw-badge mw-badge-overdue">{text}</span>'
    if urgency == Urgency.IN_PROGRESS:
        return '<span class="mw-badge mw-badge-progress">In progress</span>'
    return ""


def priority_badge(priority: Priority) -> str:
    css = {
        "High": "mw-priority-high",
        "Medium": "mw-priority-medium",
        "Low": "mw-priority-low",
    }.get(priority, "mw-priority-medium")
    return f'<span class="mw-priority-badge {css}">{priority}</span>'


def status_glyph(urgency: Urgency) -> str:
    if urgency == Urgency.OVERDUE:
        return '<span class="mw-status-icon mw-status-overdue" aria-hidden="true">!</span>'
    if urgency == Urgency.IN_PROGRESS:
        return '<span class="mw-status-icon mw-status-progress" aria-hidden="true">↻</span>'
    return '<span class="mw-status-icon mw-status-open" aria-hidden="true">◎</span>'


def format_last_done_html(row: BoardTask) -> str:
    if not row.last_done_on:
        return ""
    d = row.last_done_on
    # Mockup format: "Last done Oct 12"
    label = d.strftime("%b %d")
    return f'<p class="mw-last">Last done {label}</p>'


def stats_pills_html(*, overdue: int, in_progress: int, open_count: int) -> str:
    return (
        '<div class="mw-stats-row">'
        f'<span class="mw-stat-pill mw-stat-overdue">'
        f'<span class="mw-stat-dot" aria-hidden="true">!</span> {overdue} overdue</span>'
        f'<span class="mw-stat-pill mw-stat-progress">'
        f'<span class="mw-stat-dot" aria-hidden="true">●</span> {in_progress} in progress</span>'
        f'<span class="mw-stat-pill mw-stat-open">'
        f'<span class="mw-stat-dot" aria-hidden="true">○</span> {open_count} open</span>'
        "</div>"
    )


@st.cache_data(ttl=30)
def load_board(year: int, month: int, show_closed: bool) -> list[BoardTask]:
    store = get_store()
    templates = store.list_templates()
    completions = store.list_completions()
    today = today_in_tz()
    board = build_month_board(templates, completions, year, month, today)
    if not show_closed:
        board = [r for r in board if r.urgency not in (Urgency.DONE, Urgency.WONT_DO)]
    return board


APP_DISPLAY_NAME = "Maintenance Manager"


def _render_add_task_page() -> None:
    st.header("Add Task")
    st.caption(
        "Recurring tasks appear on the monthly board for their due month, every month, "
        "or every 2 months from a start month. "
        "One-time tasks go on the To-do list."
    )
    created = render_task_form(get_store(), None, default_month=today_in_tz().month)
    if created:
        _show_task_on_board(created)
    st.divider()
    render_inactive_tasks(get_store(), load_board.clear)


def _show_task_on_board(template: Template) -> None:
    """After a create/edit: refresh the board and open the task's details for its due month."""
    load_board.clear()
    if template.cadence == "once":
        st.session_state.page = "todo"
        st.session_state.drawer_task = None
        st.rerun()
    year = int(st.session_state.mw_board_year)
    month = int(st.session_state.mw_board_month)
    if template.cadence == "annual" or (
        template.cadence == "bimonthly" and not template.due_in_month(month)
    ):
        # Every-2-months tasks off-cycle for the current board month: show the next due month.
        if template.cadence == "bimonthly":
            month = month % 12 + 1
        else:
            month = template.due_month
        # The month picker may already be rendered this run; apply on the next run.
        st.session_state.mw_pending_board_month = month
    st.session_state.page = "board"
    st.session_state.drawer_task = (
        (template.task_id, board_period_for_task(template, year, month))
        if template.active
        else None
    )
    st.session_state.drawer_edit = False
    st.rerun()


def _render_main_hero(month_label_long: str) -> None:
    """Page title only (the app name lives in the sidebar brand, as in Gift Manager)."""
    st.markdown(
        '<div class="mw-hero">'
        f'<h1 class="mw-board-month">{month_label_long}</h1>'
        '<p class="mw-hero-sub">Monthly Board</p>'
        "</div>",
        unsafe_allow_html=True,
    )


NAV_PAGES: tuple[tuple[str, str, str], ...] = (
    ("board", "🗓️  Monthly board", "nav_board"),
    ("todo", "✅  To-do list", "todo_nav"),
    ("add_task", "📝  Add task", "add_task_nav"),
    ("contractors", "👥  Manage contractors", "nav_contractors"),
    ("settings", "⚙️  Settings", "settings_nav"),
)


def _render_sidebar_brand() -> None:
    st.markdown(
        f'<div class="mw-brand">🏠 {APP_DISPLAY_NAME}</div>'
        '<div class="mw-brand-sub">Household upkeep, month by month</div>',
        unsafe_allow_html=True,
    )


def _render_sidebar_nav() -> None:
    """Page links: the current page is highlighted, the rest read as plain links."""
    with st.container(key="mw_nav"):
        for page, label, key in NAV_PAGES:
            current = st.session_state.page == page
            if st.button(
                label,
                key=key,
                use_container_width=True,
                type="primary" if current else "tertiary",
            ):
                st.session_state.page = page
                st.rerun()


def _render_sidebar_footer(settings: Settings, today: date) -> None:
    """Notion hub, feedback, debug and today's date, at the bottom of the sidebar."""
    hub = (settings.notion_hub_url or "").strip()
    if hub.startswith(("http://", "https://")):
        st.link_button("Open Notion hub ↗", hub, use_container_width=True)
    page = st.session_state.page
    render_feedback_controls(surface="monthly" if page == "board" else page)
    if st.session_state.page == "board":
        latest = latest_session_log_path()
        with st.expander("Session debug", expanded=False):
            if latest and latest.is_file():
                st.caption(f"Latest log: `{latest.name}`")
                st.download_button(
                    "Download debug JSON",
                    data=latest.read_text(encoding="utf-8"),
                    file_name=latest.name,
                    mime="application/json",
                    use_container_width=True,
                )
            else:
                st.caption("No session log yet — open the monthly board.")
    st.caption(f"Today: {today:%a %b %-d, %Y} · {settings.timezone}")


def _render_month_chip(month_label: str) -> None:
    st.markdown(
        f'<div class="mw-month-chip" title="Selected month">'
        f'<span aria-hidden="true">📅</span> {month_label}</div>',
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(
        page_title="Maintenance Manager",
        page_icon="🏠",
        layout="wide",
        initial_sidebar_state="auto",  # open on desktop, collapsed on phones (as in Gift Manager)
    )
    enforce_access_gate()
    inject_app_styles()

    settings = get_settings()
    today = today_in_tz()

    if "page" not in st.session_state:
        st.session_state.page = "board"
    if "drawer_task" not in st.session_state:
        st.session_state.drawer_task = None
    if "drawer_edit" not in st.session_state:
        st.session_state.drawer_edit = False
    if "mw_area_filter" not in st.session_state:
        st.session_state.mw_area_filter = []
    if "mw_board_year" not in st.session_state:
        st.session_state.mw_board_year = today.year
    if "mw_board_month" not in st.session_state:
        st.session_state.mw_board_month = today.month
    pending_month = st.session_state.pop("mw_pending_board_month", None)
    if pending_month is not None:
        st.session_state.mw_board_month = pending_month
    if "mw_show_closed" not in st.session_state:
        st.session_state.mw_show_closed = False
    if "mw_type_filter" not in st.session_state:
        st.session_state.mw_type_filter = []
    if "mw_season_filter" not in st.session_state:
        st.session_state.mw_season_filter = []

    with st.sidebar:
        _render_sidebar_brand()
        _render_sidebar_nav()
        st.divider()

        if st.session_state.page == "board":
            st.markdown("**Filter by month**")
            year = st.number_input(
                "Year",
                min_value=2020,
                max_value=2035,
                key="mw_board_year",
            )
            month = st.selectbox(
                "Month",
                list(range(1, 13)),
                format_func=lambda m: date(year, m, 1).strftime("%B"),
                key="mw_board_month",
            )
            month_label = date(year, month, 1).strftime("%b %Y")
            _render_month_chip(month_label)

            show_closed = st.toggle("Show done & won't do", key="mw_show_closed")
            try:
                templates = [t for t in get_store().list_templates() if t.cadence != "once"]
                areas = sorted({t.area for t in templates})
                types = sorted({t.task_type for t in templates if t.task_type})
                seasons = sorted({t.season for t in templates if t.season})
            except Exception:
                areas = []
                types = []
                seasons = []
            # Category buttons with icons (mockup C v4)
            area_icons = {
                "HVAC": "❄️",
                "Plumbing": "💧",
                "Electrical": "⚡",
                "Laundry": "🧺",
                "Settings": "⚙️",
            }
            if areas:
                st.markdown("#### Categories")
                selected_areas = set(st.session_state.mw_area_filter)
                for area in areas:
                    icon = area_icons.get(area, "⚙️")
                    active = area in selected_areas
                    if st.button(
                        f"{icon}  {area}",
                        key=f"cat_{area}",
                        use_container_width=True,
                        type="primary" if active else "secondary",
                    ):
                        if active:
                            selected_areas.discard(area)
                        else:
                            selected_areas.add(area)
                        st.session_state.mw_area_filter = sorted(selected_areas)
                        load_board.clear()
                        st.rerun()
                if selected_areas and st.button("Clear category filters", use_container_width=True):
                    st.session_state.mw_area_filter = []
                    load_board.clear()
                    st.rerun()
                st.markdown("---")
                area_filter = list(st.session_state.mw_area_filter)
            else:
                area_filter = []
            type_filter = st.multiselect("Type", options=types, key="mw_type_filter")
            season_filter = st.multiselect("Season", options=seasons, key="mw_season_filter")
            if st.button("Refresh", use_container_width=True):
                load_board.clear()
                st.session_state.drawer_task = None
                st.session_state.mw_area_filter = []
                st.rerun()
            st.divider()
        else:
            year = today.year
            month = today.month
            show_closed = False
            area_filter = []
            type_filter = []
            season_filter = []

        _render_sidebar_footer(settings, today)

    if st.session_state.page == "contractors":
        render_contractors_admin(get_store())
        return

    if st.session_state.page == "settings":
        render_settings_page(settings)
        return

    if st.session_state.page == "todo":
        render_todo_page(get_store(), today, load_board.clear)
        return

    if st.session_state.page == "add_task":
        _render_add_task_page()
        return

    month_label_long = date(year, month, 1).strftime("%B %Y")

    _render_main_hero(month_label_long)

    try:
        board = load_board(year, month, show_closed)
    except Exception as exc:
        st.error(f"Could not load tasks: {exc}")
        st.info("Check the Notion settings in `.env` or Streamlit secrets (see README).")
        return

    if area_filter:
        board = [r for r in board if r.template.area in area_filter]
    if type_filter:
        board = [r for r in board if r.template.task_type in type_filter]
    if season_filter:
        board = [r for r in board if r.template.season in season_filter]

    trace = BoardSessionTrace(
        month_key=f"{year:04d}-{month:02d}",
        filters={
            "areas": area_filter,
            "types": type_filter,
            "seasons": season_filter,
        },
    )
    trace.record_board(board)
    session_log = build_session_log(trace)
    log_path = write_session_log(session_log)
    st.session_state.mw_session_debug_log = session_log
    st.session_state.mw_session_debug_path = str(log_path) if log_path else None

    overdue_n = sum(1 for r in board if r.urgency == Urgency.OVERDUE)
    inprog_n = sum(1 for r in board if r.urgency == Urgency.IN_PROGRESS)
    open_n = sum(1 for r in board if r.urgency == Urgency.NORMAL)

    pill_row, sort_col = st.columns([3, 1])
    with pill_row:
        st.markdown(
            stats_pills_html(
                overdue=overdue_n,
                in_progress=inprog_n,
                open_count=open_n,
            ),
            unsafe_allow_html=True,
        )
    with sort_col:
        st.selectbox(
            "Sorted by",
            ["Priority (High → Low)"],
            index=0,
            label_visibility="visible",
        )

    if not board:
        st.success("Nothing open for this month — or all tasks are complete.")
    else:
        store = get_store()
        for row in board:
            t = row.template
            badge = urgency_badge(row.urgency, period=row.period)
            prio = priority_badge(t.priority)
            glyph = status_glyph(row.urgency)
            last_html = format_last_done_html(row)

            title_html = (
                f'<div class="mw-card-title-block">'
                f"{glyph}"
                f'<span class="mw-task-title">{display_task_name(t.name)}</span>'
                f"</div>"
                f"{last_html}"
            )
            meta_badges_html = f'<span class="mw-card-meta-badges">{prio}{badge}</span>'

            if row.urgency in (Urgency.DONE, Urgency.WONT_DO):
                closed_html = (
                    f"{title_html}"
                    f'<div class="mw-card-meta-row mw-card-meta-row--closed">'
                    f"{meta_badges_html}</div>"
                )
                st.markdown(
                    f'<div class="mw-task-card {urgency_class(row.urgency)}">{closed_html}</div>',
                    unsafe_allow_html=True,
                )
                det_col, reopen_col, _ = st.columns([1, 1, 3])
                if det_col.button("Details", key=f"det_{t.task_id}_{row.period}"):
                    st.session_state.drawer_task = (t.task_id, row.period)
                    st.session_state.drawer_edit = False
                    st.rerun()
                if reopen_col.button(
                    "Reopen",
                    key=f"reopen_{t.task_id}_{row.period}",
                    help="Undo Done / Won't do for this month",
                ):
                    try:
                        store.delete_completion(t.task_id, row.period)
                        load_board.clear()
                        st.rerun()
                    except Exception as err:
                        st.warning(str(err))
                continue

            # Keyed so the card CSS can target it (white card on the tinted page, as in Gift).
            with st.container(border=True, key=f"mw_card_{t.task_id}_{row.period}"):
                uclass = urgency_class(row.urgency)
                st.markdown(
                    f'<div class="mw-task-shell {uclass} mw-task--open">{title_html}</div>',
                    unsafe_allow_html=True,
                )
                meta_left, meta_right = st.columns(
                    [11, 4],
                    gap="small",
                    vertical_alignment="center",
                )
                with meta_left:
                    st.markdown(
                        f'<div class="mw-card-meta-row mw-card-meta-row--open">'
                        f"{meta_badges_html}</div>",
                        unsafe_allow_html=True,
                    )
                with meta_right:
                    det_key = f"det_{t.task_id}_{row.period}"
                    if st.button("Details", key=det_key, type="secondary"):
                        st.session_state.drawer_task = (t.task_id, row.period)
                        st.session_state.drawer_edit = False
                        st.rerun()
                notes_key = f"notes_{t.task_id}_{row.period}"
                notes = st.text_input(
                    "Completion note",
                    key=notes_key,
                    placeholder="Add note for this completion (optional)",
                    label_visibility="collapsed",
                )
                b1, b2, b3 = st.columns(3)
                prog_key = f"prog_{t.task_id}_{row.period}"
                with b1:
                    if st.button("In progress", key=prog_key, use_container_width=True):
                        try:
                            store.upsert_completion(
                                t.task_id, row.period, "in_progress", today, notes or ""
                            )
                            load_board.clear()
                            st.rerun()
                        except Exception as err:
                            st.warning(str(err))
                with b2:
                    wont_key = f"wont_{t.task_id}_{row.period}"
                    if st.button("Won't do", key=wont_key, use_container_width=True):
                        try:
                            store.upsert_completion(
                                t.task_id, row.period, "wont_do", today, notes or ""
                            )
                            load_board.clear()
                            st.rerun()
                        except Exception as err:
                            st.warning(str(err))
                with b3:
                    done_key = f"done_{t.task_id}_{row.period}"
                    if st.button(
                        "Done",
                        key=done_key,
                        type="primary",
                        use_container_width=True,
                    ):
                        try:
                            store.upsert_completion(
                                t.task_id, row.period, "done", today, notes or ""
                            )
                            load_board.clear()
                            st.rerun()
                        except Exception as err:
                            st.warning(str(err))

    if st.session_state.drawer_task:
        st.markdown(
            '<span class="mw-drawer-backdrop-anchor" aria-hidden="true"></span>',
            unsafe_allow_html=True,
        )
        if st.button(
            "Close details overlay",
            key="mw_drawer_backdrop",
            type="secondary",
            help="Click the dimmed board area to close",
        ):
            st.session_state.drawer_task = None
            st.session_state.drawer_edit = False
            st.rerun()

        with st.container():
            st.markdown(
                '<span class="mw-drawer-overlay-mount" aria-hidden="true"></span>',
                unsafe_allow_html=True,
            )
            close_col, title_col = st.columns([1, 5], vertical_alignment="center")
            with close_col:
                if st.button("←", key="mw_drawer_close", help="Close details", type="secondary"):
                    st.session_state.drawer_task = None
                    st.session_state.drawer_edit = False
                    st.rerun()
            with title_col:
                st.markdown("**Details**")
            tid, period = st.session_state.drawer_task
            match = next(
                (r for r in board if r.template.task_id == tid and r.period == period),
                None,
            )
            if match:
                edit = st.toggle("Edit mode", value=st.session_state.drawer_edit)
                st.session_state.drawer_edit = edit
                saved = render_drawer(match, get_store(), editing=edit, on_change=load_board.clear)
                if saved:
                    _show_task_on_board(saved)
            else:
                st.caption("Task not found in the current board view.")
                if st.button("← Back", key="mw_drawer_close_empty", type="secondary"):
                    st.session_state.drawer_task = None
                    st.rerun()


if __name__ == "__main__":
    main()
