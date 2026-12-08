"""In-memory TaskStore for tests (no Notion in CI)."""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import date

from maintenance_manager.models import Completion, CompletionStatus, Contractor, Template
from maintenance_manager.store.base import TaskStore


def sample_templates() -> list[Template]:
    return [
        Template(
            task_id="hvac-filter-monthly",
            name="Replace HVAC filter",
            due_month=1,
            area="HVAC",
            cadence="monthly",
            month_name="January",
            task_type="Replace",
            effort="XS",
            priority="High",
            stable_key="replace hvac filter|hvac|monthly",
        ),
        Template(
            task_id="hvac-service-heat",
            name="Service heating",
            due_month=10,
            area="HVAC",
            month_name="October",
            task_type="Service",
            effort="M",
            priority="High",
        ),
        Template(
            task_id="gfci-april",
            name="Electrical: Test GFCI outlets",
            due_month=4,
            area="Electrical",
            month_name="April",
            task_type="Inspect/Test",
            effort="XS",
            priority="High",
        ),
        Template(
            task_id="dryer-vent",
            name="Laundry: Professional dryer vent cleaning",
            due_month=3,
            area="Laundry",
            month_name="March",
            task_type="Service",
            effort="S",
            priority="High",
        ),
        Template(
            task_id="todo-light-switch",
            name="Replace hallway light switch",
            due_month=1,
            area="Electrical",
            cadence="once",
            priority="Medium",
            stable_key="replace hallway light switch|electrical|once",
        ),
    ]


class FakeTaskStore(TaskStore):
    def __init__(self) -> None:
        self.templates = sample_templates()
        self.completions = [
            Completion(
                completion_id="c1",
                task_id="gfci-april",
                period="2026-04",
                status="done",
                completed_on=date(2026, 4, 30),
                notes="All bathrooms OK",
            )
        ]
        self.contractors: list[Contractor] = []

    def list_templates(self) -> list[Template]:
        return [t for t in self.templates if t.active]

    def list_completions(self) -> list[Completion]:
        return list(self.completions)

    def upsert_completion(
        self,
        task_id: str,
        period: str,
        status: CompletionStatus,
        completed_on: date | None,
        notes: str,
    ) -> Completion:
        existing = next(
            (c for c in self.completions if c.task_id == task_id and c.period == period), None
        )
        row = Completion(
            completion_id=existing.completion_id if existing else uuid.uuid4().hex[:12],
            task_id=task_id,
            period=period,
            status=status,
            completed_on=completed_on,
            notes=notes,
        )
        self.completions = [c for c in self.completions if c is not existing] + [row]
        return row

    def list_templates_all(self) -> list[Template]:
        return list(self.templates)

    def delete_completion(self, task_id: str, period: str) -> bool:
        before = len(self.completions)
        self.completions = [
            c for c in self.completions if not (c.task_id == task_id and c.period == period)
        ]
        return len(self.completions) < before

    def list_contractors(self, *, active_only: bool = True) -> list[Contractor]:
        return [c for c in self.contractors if c.active or not active_only]

    def upsert_contractor(self, contractor: Contractor) -> Contractor:
        if not contractor.contractor_id:
            contractor = replace(contractor, contractor_id=uuid.uuid4().hex[:12])
        self.contractors = [
            c for c in self.contractors if c.contractor_id != contractor.contractor_id
        ] + [contractor]
        return contractor

    def update_task(self, template: Template) -> Template:
        for i, t in enumerate(self.templates):
            if t.task_id == template.task_id:
                self.templates[i] = template
                return template
        msg = f"Unknown task_id: {template.task_id}"
        raise KeyError(msg)

    def create_task(self, template: Template) -> Template:
        created = replace(template, task_id=uuid.uuid4().hex[:12])
        self.templates.append(created)
        return created
