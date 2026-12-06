"""Add-task and edit-task persistence (Notion contract + in-memory fake)."""

from __future__ import annotations

from dataclasses import replace
from unittest.mock import MagicMock

import pytest

from maintenance_manager.config import Settings, get_settings
from maintenance_manager.integrations.notion import client as nc
from maintenance_manager.models import Template
from maintenance_manager.store.notion import NotionTaskStore
from maintenance_manager.ui.views.task_form import finalize_new_task
from tests.fake_store import FakeTaskStore


def test_fake_store_create_assigns_id_and_update_persists(fake_store: FakeTaskStore) -> None:
    created = fake_store.create_task(
        Template(task_id="", name="Clean gutters", due_month=11, area="Exterior")
    )
    assert created.task_id
    edited = replace(created, name="Clean all gutters", cadence="monthly", active=False)
    fake_store.update_task(edited)
    assert next(t for t in fake_store.templates if t.task_id == created.task_id) == edited


def test_finalize_new_task_fills_month_label_and_stable_key() -> None:
    annual = finalize_new_task(
        Template(task_id="", name="Flush  Water Heater", due_month=9, area="Plumbing")
    )
    assert annual.month_name == "September"
    assert annual.stable_key == "flush water heater|plumbing|september"

    monthly = finalize_new_task(
        Template(task_id="", name="Run disposal", due_month=1, area="Appliances", cadence="monthly")
    )
    assert monthly.stable_key == "run disposal|appliances|monthly"


@pytest.fixture
def notion_settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("NOTION_API_KEY", "secret_test")
    monkeypatch.setenv("TASKS_DS_ID", "tasks-ds")
    monkeypatch.setenv("CONTRACTORS_DS_ID", "ctr-ds")
    monkeypatch.setenv("COMPLETIONS_DS_ID", "cmp-ds")
    get_settings.cache_clear()
    yield get_settings()
    get_settings.cache_clear()


def test_notion_create_task_posts_to_tasks_data_source(
    notion_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict = {}

    def fake_create(*, parent: dict, properties: dict) -> dict:
        captured["parent"] = parent
        captured["properties"] = properties
        return {
            "id": "new-page",
            "properties": {"Task": {"type": "title", "title": [{"plain_text": "Clean gutters"}]}},
        }

    mock_client = MagicMock()
    mock_client.pages.create.side_effect = fake_create
    monkeypatch.setattr(nc, "make_client", lambda _key: mock_client)

    template = finalize_new_task(
        Template(task_id="", name="Clean gutters", due_month=11, area="Exterior", cadence="annual")
    )
    created = NotionTaskStore(notion_settings).create_task(template)

    assert captured["parent"] == {"type": "data_source_id", "data_source_id": "tasks-ds"}
    props = captured["properties"]
    assert props["Task"]["title"][0]["text"]["content"] == "Clean gutters"
    assert props["Cadence"] == {"select": {"name": "Annual"}}
    assert props["Month"] == {"select": {"name": "November"}}
    assert props["Stable key"]["rich_text"][0]["text"]["content"] == template.stable_key
    assert created.task_id == "new-page"


def test_notion_update_task_writes_cadence(
    notion_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict = {}

    def fake_update(*, page_id: str, properties: dict) -> dict:
        captured["properties"] = properties
        return {"id": page_id, "properties": {}}

    mock_client = MagicMock()
    mock_client.pages.update.side_effect = fake_update
    monkeypatch.setattr(nc, "make_client", lambda _key: mock_client)

    NotionTaskStore(notion_settings).update_task(
        Template(task_id="p1", name="Filter", due_month=1, area="HVAC", cadence="monthly")
    )
    assert captured["properties"]["Cadence"] == {"select": {"name": "Monthly"}}
    assert "Stable key" not in captured["properties"]
