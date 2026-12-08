"""Trades (kinds of contractor). Same options as the Notion "Trade" selects on [MM] Tasks
and [MM] Contractors."""

from __future__ import annotations

from maintenance_manager.models import Contractor, Template

TRADES = [
    "Plumber",
    "HVAC",
    "Electrician",
    "General",
    "Duct cleaning",
    "Pest",
    "Appliances",
    "Exterior",
    "Landscaping",
    "Other",
]


def trade_choices(current: str = "") -> list[str]:
    """Trade options for a form; keeps a value added in Notion so saving never drops it."""
    if current and current not in TRADES:
        return [*TRADES, current]
    return list(TRADES)


def effective_trade(template: Template, contractors: dict[str, Contractor]) -> str:
    """The trade a task needs: its own Trade if set, else its linked contractor's trade."""
    if template.trade:
        return template.trade
    contractor = contractors.get(template.contractor_id or "")
    return contractor.trade if contractor else ""
