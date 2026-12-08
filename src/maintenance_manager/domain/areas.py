"""Areas: the one category shared by tasks and contractors. Same options as the Notion
"Area" selects on [MM] Tasks and [MM] Contractors."""

from __future__ import annotations

AREAS = [
    "HVAC",
    "Plumbing",
    "Exterior",
    "Laundry",
    "Appliances",
    "Safety",
    "Pest",
    "Electrical",
    "Other",
]


def area_choices(current: str = "") -> list[str]:
    """Area options for a form; keeps a value added in Notion so saving never drops it."""
    if current and current not in AREAS:
        return [*AREAS, current]
    return list(AREAS)
