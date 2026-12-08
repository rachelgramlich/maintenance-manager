from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Literal

CompletionStatus = Literal["in_progress", "done", "wont_do"]
Cadence = Literal["monthly", "bimonthly", "annual", "once"]
# Recurring cadences that repeat every N months, counted from the template's due (start) month.
MONTH_INTERVALS: dict[str, int] = {"monthly": 1, "bimonthly": 2}
ONE_TIME_PERIOD = "once"  # completion period for one-time (to-do list) tasks
Priority = Literal["High", "Medium", "Low"]


class Urgency(StrEnum):
    OVERDUE = "overdue"
    IN_PROGRESS = "in_progress"
    NORMAL = "normal"
    DONE = "done"
    WONT_DO = "wont_do"


@dataclass(frozen=True)
class Template:
    """Task template: annual (one board month per year), monthly (every month),
    bimonthly (every 2 months from its start month), or once (a one-time to-do
    list item that never appears on the monthly board)."""

    task_id: str
    name: str
    due_month: int  # annual: assigned month; bimonthly: start month; monthly: anchor (1)
    area: str
    cadence: Cadence = "annual"
    active: bool = True
    month_name: str = ""
    task_type: str = ""
    effort: str = ""
    priority: Priority = "Medium"
    season: str = ""
    instructions: str = ""
    contractor_id: str | None = None
    diy: bool = False  # you do it yourself; no contractor
    stable_key: str = ""
    notion_url: str = ""

    @property
    def month_interval(self) -> int | None:
        """Months between occurrences for every-N-months cadences, else None."""
        return MONTH_INTERVALS.get(self.cadence)

    def due_in_month(self, month: int) -> bool:
        """True when a recurring task falls in ``month`` (1-12)."""
        interval = self.month_interval
        if interval is None:
            return self.cadence == "annual" and month == self.due_month
        return (month - self.due_month) % interval == 0

    def period_key(self, year: int, *, board_month: int | None = None) -> str:
        if self.cadence == "once":
            return ONE_TIME_PERIOD
        if self.cadence in MONTH_INTERVALS and board_month is not None:
            month = board_month
        else:
            month = self.due_month
        return f"{year:04d}-{month:02d}"


@dataclass(frozen=True)
class Contractor:
    contractor_id: str
    name: str
    area: str
    phone: str = ""
    email: str = ""
    website: str = ""
    notes: str = ""
    active: bool = True
    notion_url: str = ""
    linked_task_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class Completion:
    completion_id: str
    task_id: str
    period: str  # YYYY-MM
    status: CompletionStatus
    completed_on: date | None
    notes: str = ""
    notion_url: str = ""


@dataclass(frozen=True)
class BoardTask:
    template: Template
    period: str
    urgency: Urgency
    last_done_on: date | None
    last_done_notes: str
    completion_notes: str = ""
