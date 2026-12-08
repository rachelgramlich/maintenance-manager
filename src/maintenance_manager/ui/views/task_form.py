"""Task template form shared by the drawer's edit mode and the Add task page."""

from __future__ import annotations

from dataclasses import replace

import streamlit as st

from maintenance_manager.domain.areas import AREAS
from maintenance_manager.domain.schedule import MONTH_LABELS
from maintenance_manager.migration.keys import stable_key
from maintenance_manager.models import Template
from maintenance_manager.store.base import TaskStore

PRIORITIES = ["High", "Medium", "Low"]
TYPES = ["Replace", "Service", "Clean", "Inspect/Test", ""]
EFFORTS = ["XS", "S", "M", ""]
SEASONS = ["", "Winter", "Spring", "Summer", "Fall"]
MONTH_LABEL_OPTIONS = [""] + [MONTH_LABELS[m] for m in range(1, 13)]
CADENCES = ["annual", "monthly", "bimonthly", "once"]
CADENCE_LABELS = {
    "annual": "Annual (once a year)",
    "monthly": "Monthly (every month)",
    "bimonthly": "Every 2 months",
    "once": "One-time (to-do list)",
}
NO_CONTRACTOR = "— none —"
DIY_OPTION = "DIY"


def _index(options: list[str], value: str, fallback: int) -> int:
    return options.index(value) if value in options else fallback


def with_current(options: list[str], value: str) -> list[str]:
    """Options plus a value added in Notion, so saving the form never silently drops it."""
    return options if not value or value in options else [*options, value]


def bimonthly_months_label(start_month: int) -> list[str]:
    """Month names an every-2-months task falls in, starting from ``start_month``."""
    return [MONTH_LABELS[(start_month - 1 + i) % 12 + 1] for i in range(0, 12, 2)]


def finalize_new_task(template: Template) -> Template:
    """Fill derived fields for a brand-new task (month label, stable key)."""
    month_name = template.month_name
    if template.cadence == "annual" and not month_name:
        month_name = MONTH_LABELS[template.due_month]
    month_token = {
        "monthly": "monthly",
        "once": "once",
        "bimonthly": f"every 2 months from {MONTH_LABELS[template.due_month]}",
    }.get(template.cadence, month_name)
    key = stable_key(template.name, template.area, month_token)
    return replace(template, month_name=month_name, stable_key=key)


def render_task_form(
    store: TaskStore,
    existing: Template | None,
    *,
    default_month: int = 1,
    default_cadence: str = "annual",
) -> Template | None:
    """Render the task form. Returns the saved template on the run where Save was pressed."""
    t = existing or Template(
        task_id="",
        name="",
        due_month=default_month,
        area="Other",
        cadence=default_cadence,  # type: ignore[arg-type]
    )
    prefix = f"task_{t.task_id}" if existing else "task_new"

    name = st.text_input("Task name", value=t.name, key=f"{prefix}_name")
    instructions = st.text_area(
        "Instructions",
        value=t.instructions,
        height=120,
        help="How to do the task. Paste URLs here if you need reference links.",
        key=f"{prefix}_instructions",
    )
    areas = with_current(AREAS, t.area)
    area = st.selectbox(
        "Area", areas, index=_index(areas, t.area, len(AREAS) - 1), key=f"{prefix}_area"
    )
    priority = st.selectbox(
        "Priority",
        PRIORITIES,
        index=_index(PRIORITIES, t.priority, 1),
        key=f"{prefix}_priority",
    )
    types = with_current(TYPES, t.task_type)
    task_type = st.selectbox(
        "Type", types, index=_index(types, t.task_type, len(TYPES) - 1), key=f"{prefix}_type"
    )
    efforts = with_current(EFFORTS, t.effort)
    effort = st.selectbox(
        "Effort",
        efforts,
        index=_index(efforts, t.effort, len(EFFORTS) - 1),
        key=f"{prefix}_effort",
    )
    seasons = with_current(SEASONS, t.season)
    season = st.selectbox(
        "Season", seasons, index=_index(seasons, t.season, 0), key=f"{prefix}_season"
    )
    cadence = st.selectbox(
        "Cadence",
        CADENCES,
        index=_index(CADENCES, t.cadence, 0),
        format_func=CADENCE_LABELS.__getitem__,
        help="One-time tasks go on the To-do list instead of the monthly board.",
        key=f"{prefix}_cadence",
    )
    due_month = t.due_month
    month_name = t.month_name
    if cadence != "once":
        bimonthly = cadence == "bimonthly"
        due_month = st.selectbox(
            "Start month" if bimonthly else "Due month",
            list(range(1, 13)),
            index=max(0, t.due_month - 1),
            format_func=lambda m: MONTH_LABELS[m],
            help=(
                "The first month the task shows on the board. It then repeats every "
                "2 months (for example January, March, May…)."
                if bimonthly
                else "For annual tasks, the month the task shows on the board."
            ),
            key=f"{prefix}_due_month",
        )
        if bimonthly:
            st.caption("Shows on the board in: " + ", ".join(bimonthly_months_label(due_month)))
    if existing and cadence not in ("once", "bimonthly"):
        month_name = st.selectbox(
            "Month label",
            MONTH_LABEL_OPTIONS,
            index=_index(MONTH_LABEL_OPTIONS, t.month_name, 0),
            key=f"{prefix}_month_label",
        )
    active = st.toggle("Active", value=t.active, key=f"{prefix}_active")

    # Contractors in this task's area come first.
    contractors = sorted(store.list_contractors(), key=lambda c: c.area != area)
    ctr_names = [NO_CONTRACTOR, DIY_OPTION] + [c.name for c in contractors]
    ctr_ids: list[str | None] = [None, None] + [c.contractor_id for c in contractors]
    sel = 1 if t.diy and not t.contractor_id else 0
    if t.contractor_id in ctr_ids:
        sel = ctr_ids.index(t.contractor_id)
    ctr_pick = st.selectbox("Contractor", ctr_names, index=sel, key=f"{prefix}_contractor")
    ctr_id = ctr_ids[ctr_names.index(ctr_pick)]
    is_diy = ctr_pick == DIY_OPTION

    label = "Save task" if existing else "Add task"
    if not st.button(label, type="primary", key=f"{prefix}_save"):
        return None
    if not name.strip():
        st.warning("Task name is required.")
        return None

    draft = replace(
        t,
        name=name.strip(),
        due_month=due_month,
        area=area,
        active=active,
        month_name=month_name,
        task_type=task_type,
        effort=effort,
        priority=priority,  # type: ignore[arg-type]
        season=season,
        instructions=instructions,
        contractor_id=ctr_id,
        diy=is_diy,
        cadence=cadence,  # type: ignore[arg-type]
    )
    try:
        if existing:
            return store.update_task(draft)
        return store.create_task(finalize_new_task(draft))
    except Exception as err:
        st.warning(f"Couldn't save the task: {err}")
    return None
