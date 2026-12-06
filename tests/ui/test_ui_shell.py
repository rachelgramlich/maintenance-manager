"""Shared UI shell (docs/UI_SHELL.md): utilities live in the sidebar, the main area stays clean."""

from __future__ import annotations

import pytest

from tests.ui.ui_source import apptest_start_app

pytestmark = pytest.mark.holistic_ui_smoke


def _types(node) -> list[str]:
    found = [getattr(node, "type", "")]
    for child in getattr(node, "children", {}).values():
        found.extend(_types(child))
    return found


def _labels(node) -> list[str]:
    found = [getattr(node, "label", "") or ""]
    for child in getattr(node, "children", {}).values():
        found.extend(_labels(child))
    return found


def test_sidebar_holds_brand_nav_notion_and_feedback() -> None:
    at = apptest_start_app(timeout=120)
    sidebar_md = " ".join(m.value or "" for m in at.sidebar.markdown)
    assert "mw-brand" in sidebar_md
    assert "Maintenance Manager" in sidebar_md

    labels = _labels(at.sidebar)
    for page in ("Monthly board", "To-do list", "Add task", "Manage contractors", "Settings"):
        assert any(page in label for label in labels), f"sidebar page link missing: {page}"
    assert "Open Notion hub ↗" in labels
    assert "popover" in _types(at.sidebar), "Send feedback belongs in the sidebar"


def test_main_area_has_no_utility_links() -> None:
    at = apptest_start_app(timeout=120)
    main_types = _types(at.main)
    assert "popover" not in main_types, "Send feedback must not render in the main area"
    assert "Open Notion hub ↗" not in _labels(at.main)
