# Maintenance Manager — feature scope

**Product:** B & R Home Maintenance · **UI:** mockup C (monthly board + details drawer + Manage contractors)

## v1 — Monthly checklist (Notion-backed)

- **This month** view and month picker in sidebar (no calendar grid).
- Tasks for selected month from **`[MW] Tasks`** (xlsx-style: one row per task per month).
- **Done**, **Won’t do**, and **In progress**; completion **notes** on act only (stored in **`[MW] Completions`**).
- **Unmarked** work **carries** as **overdue** into later months (implicit; no Defer button).
- **Urgency:** overdue (red), open, in-progress badge. No due-soon window — scheduling is by month only.
- **Sort:** urgency bucket (overdue → in progress → open), then **priority** (High → Low), area, name.
- **Last done** + last completion note from completions log.
- Filter by **area** (and optional type / season).
- **Details drawer:** instructions (URLs inline), contractor (relation); view + **edit** template fields (Edit mode toggle).
- **Add task:** sidebar page to create a new task template (annual, monthly, or one-time); opens it on the board (or the To-do list) after saving.
- **To-do list:** sidebar page for one-time jobs (Cadence **One-time**) Quick-add at the top, grouped by **Area** (Other last), each item showing its contractor or “No contractor yet”, In progress / Won't do / Done per item; done items drop off unless **Show done & won't do** is on. One-time tasks never appear on the monthly board. Completions use period `once`.
- **Manage contractors:** CRUD + “used by N tasks”; link from drawer. Contractors have an **Area** (same field as tasks; an area added later in Notion is kept, not overwritten).
- **DIY:** pick **DIY** in the Contractor picker (task form and to-do quick-add) to mark a task you do yourself; it shows as DIY instead of “No contractor yet”. Backed by a **DIY** checkbox on [MM] Tasks.
- **Shared Area:** tasks and contractors use one **Area** select. A task can have an Area with no contractor yet; the task form lists contractors in the task's Area first.
- **Completion history:** the drawer lists every completion for a task; change status, date or notes, or delete one (moves it to Notion's trash).
- **Reopen:** with **Show done & won't do** on, closed board cards have **Reopen** (removes that month's completion) and **Details**.
- **Inactive tasks:** listed under **Add task**; **Reactivate** or edit them without opening Notion.
- **Source of truth:** **Notion** (three databases).
- One-time **migration** from Ocala xlsx `Home Maintenance` tab.
- Streamlit app; develop in Cursor.

**v1 does not include:** Google Calendar, proactive phone reminders, Google Sheet as live backend, calendar UI.

## v2 — Google Calendar

- Dedicated **Home maintenance** calendar; series from tasks.
- Sync on status changes; partner subscribes for reminders.
- OAuth/calendar setup at v2.

## v1.1 (optional)

- Weekly email digest (GitHub Action + Notion query).

## Revision log

| Date | Change |
|------|--------|
| 2026-11-17 | v1 month view, done/won’t do, implicit rollover |
| 2026-11-19 | In progress, contractors, drawer, Notion pivot |
| 2026-11-19 | Sheet backend removed from v1 scope |
| 2026-11-19 | Drop due-soon; urgency is month-only |