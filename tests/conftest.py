"""Shared pytest fixtures: every test gets an in-memory store, never Notion."""

from __future__ import annotations

import pytest

from maintenance_manager.config import get_settings
from maintenance_manager.store import factory
from tests.fake_store import FakeTaskStore


@pytest.fixture(autouse=True)
def fake_store(monkeypatch: pytest.MonkeyPatch) -> FakeTaskStore:
    """Replace ``get_store`` so UI and domain tests run against in-memory sample data."""
    store = FakeTaskStore()
    monkeypatch.setattr(factory, "get_store", lambda: store)
    get_settings.cache_clear()
    yield store
    get_settings.cache_clear()
