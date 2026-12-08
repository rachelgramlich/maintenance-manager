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
- **To-do list:** sidebar page for one-time jobs (Cadence **One-time**) such as things for the electrician, the plumber, or DIY. Quick-add at the top, grouped by the linked contractor's trade (no contractor → **DIY**), In progress / Won't do / Done per item; done items drop off unless **Show done & won't do** is on. One-time tasks never appear on the monthly board. Completions use period `once`.
- **Manage contractors:** CRUD + “used by N tasks”; link from drawer. Trade offers every option of the Notion select (a trade added later in Notion is kept, not overwritten).
- **Trade on tasks:** any task (recurring or one-time) can be assigned a Trade (Plumber, Electrician, …) with no contractor yet; the to-do list groups by it, and the drawer shows it. Backed by a **Trade** select on [MM] Tasks. Link a real contractor later.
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