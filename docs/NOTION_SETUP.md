# Notion setup — Maintenance Manager

Created **2026-11-19** in your workspace via Cursor Notion connection.

## Hub page

**[B & R Home Maintenance (Maintenance Manager)](https://app.notion.com/p/41deab9e05398149bde2d52d4d86f912)**

Child databases live under this page.

## Databases

| Database | Notion URL | Data source ID (`collection://…`) |
|----------|------------|-------------------------------------|
| **[MW] Contractors** | https://app.notion.com/p/41deab9e0539814c9aaccbdaa47388e4 | `41deab9e-0539-81c9-b8c7-000b4652624d` |
| **[MW] Tasks** | https://app.notion.com/p/41deab9e0539818ba07befad106f90e2 | `41deab9e-0539-81e4-909b-000bf0fd4350` |
| **[MW] Completions** | https://app.notion.com/p/41deab9e0539819aba01e7938c59fdec | `41deab9e-0539-813a-8f1e-000bcecab247` |

Relations:

- **Tasks** ↔ **Contractors** (`Contractor` / `Tasks`)
- **Completions** ↔ **Tasks** (`Task` / `Completions`)

## Area

`[MM] Tasks` → **Area** and `[MM] Contractors` → **Area** are the same select with the same nine options (HVAC, Plumbing, Exterior, Laundry, Appliances, Safety, Pest, Electrical, Other). One field: it categorises a task and says what kind of work a contractor does.

## Cadence options

`[MM] Tasks` → **Cadence** select: `Annual`, `Monthly`, `One-time`. `One-time` rows are to-do list items (not on the monthly board); their completion rows use **Period** `once`. The API adds the `One-time` option the first time the app saves such a task, as long as the integration can edit the database; you can also add it by hand.

## App integration (you)

1. [Create a Notion integration](https://www.notion.so/my-integrations) (internal).
2. On the hub page, **⋯ → Connections → Add** your integration (grants all child DBs).
3. Copy the secret → `NOTION_API_KEY` in `.env` / Streamlit secrets.
4. Set data source IDs (see `.env.example`).

The databases created here are visible to **Cursor’s Notion MCP**; your **Streamlit** integration is a separate token with access to the same pages.

## Optional `[MW CI]` copies

For safe migration dry-runs, duplicate the three databases into a `[MW CI]` page and point a `notion` dev env at those IDs.

## Legacy

Do not import new work into **`__Deprecated_Home maintenance tasks`** (`collection://d7cb0608-b694-4103-b3ce-65af4fc82d3c`). Use **`[MW] Tasks`** after xlsx migration.
## DIY

`[MM] Tasks` → **DIY** checkbox: you do this task yourself. Pick **DIY** in the Contractor picker in the app; it is cleared when a contractor is linked.
