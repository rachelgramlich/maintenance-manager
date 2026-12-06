"""Add-task and edit-task persistence (local store + Notion contract)."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from maintenance_manager.config import Settings, get_settings
from maintenance_manager.integrations.notion import client as nc
from maintenance_manager.models import Template
from maintenance_manager.store.factory import get_store
from maintenance_manager.store.local import LocalTaskStore
from maintenance_manager.store.notion import NotionTaskStore
from maintenance_manager.ui.views.task_form import finalize_new_task


def _local() -> LocalTaskStore:
    store = get_store()
    assert isinstance(store, LocalTaskStore)
    return store


def test_local_create_task_assigns_id_and_persists() -> None:
    store = _local()
    before = len(store.list_templates())
    created = store.create_task(
        Template(task_id="", name="Clean gutters", due_month=11, area="Exterior")
    )
    assert created.task_id
    templates = store.list_templates()
    assert len(templates) == before + 1
    assert next(t for t in templates if t.task_id == created.task_id).name == "Clean gutters"


def test_local_update_task_persists_every_field() -> None:
    store = _local()
    original = next(t for t in store.list_templates() if t.task_id == "gfci-april")
    edited = Template(
        task_id=original.task_id,
        name="Test GFCI outlets",
        due_month=6,
        area="Safety",
        cadence="monthly",
        active=False,
        month_name="June",
        task_type="Inspect/Test",
        effort="S",
        priority="Low",
        season="Summer",
        instructions="Press test, then reset.",
        stable_key=original.stable_key,
    )
    store.update_task(edited)
    reloaded = next(t for t in store.list_templates() if t.task_id == "gfci-april")
    assert reloaded == edited


def test_local_update_unknown_task_raises() -> None:
    with pytest.raises(KeyError):
        _local().update_task(Template(task_id="nope", name="x", due_month=1, area="Other"))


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
    monkeypatch.setenv("STORE", "notion")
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
