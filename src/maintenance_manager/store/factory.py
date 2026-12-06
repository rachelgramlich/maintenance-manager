from __future__ import annotations

from maintenance_manager.config import get_settings
from maintenance_manager.store.base import TaskStore
from maintenance_manager.store.notion import NotionTaskStore


def get_store() -> TaskStore:
    return NotionTaskStore(get_settings())
