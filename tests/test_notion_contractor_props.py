"""Contractor writes/reads must match the real Notion property types.

[MM] Contractors has Phone as phone_number, Email as email and Website as url.
Sending rich_text for those made Notion reject every contractor save with
"Phone is expected to be phone_number. Email is expected to be email."
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from maintenance_manager.config import Settings, get_settings
from maintenance_manager.integrations.notion import client as nc
from maintenance_manager.integrations.notion.mappers import page_to_contractor
from maintenance_manager.models import Contractor
from maintenance_manager.store.notion import NotionTaskStore


def _page(props: dict, page_id: str = "ctr-1") -> dict:
    return {"id": page_id, "url": "https://notion.so/x", "properties": props}


def _echo_page(properties: dict, page_id: str = "ctr-new") -> dict:
    """Build the page Notion would return for the written properties."""
    out: dict = {}
    for name, value in properties.items():
        (ptype,) = value.keys()
        if ptype in ("title", "rich_text"):
            parts = [{"plain_text": p["text"]["content"]} for p in value[ptype]]
            out[name] = {"type": ptype, ptype: parts}
        else:
            out[name] = {"type": ptype, ptype: value[ptype]}
    return _page(out, page_id)


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> NotionTaskStore:
    monkeypatch.setenv("NOTION_API_KEY", "secret_test")
    monkeypatch.setenv("TASKS_DS_ID", "tasks-ds")
    monkeypatch.setenv("CONTRACTORS_DS_ID", "ctr-ds")
    monkeypatch.setenv("COMPLETIONS_DS_ID", "cmp-ds")
    get_settings.cache_clear()
    settings: Settings = get_settings()
    client = MagicMock()
    client.pages.create.side_effect = lambda parent, properties: _echo_page(properties)
    client.pages.update.side_effect = lambda page_id, properties: _echo_page(properties, page_id)
    monkeypatch.setattr(nc, "make_client", lambda _key: client)
    yield NotionTaskStore(settings)
    get_settings.cache_clear()


def test_create_contractor_writes_phone_email_url_types(store: NotionTaskStore) -> None:
    saved = store.upsert_contractor(
        Contractor(
            contractor_id="",
            name="Lyons Plumbing",
            area="Plumbing",
            phone=" 555-123-4567 ",
            email="office@lyons.example",
            website="https://lyons.example",
            notes="Ask for Pat",
        )
    )
    props = store._client.pages.create.call_args.kwargs["properties"]
    assert props["Phone"] == {"phone_number": "555-123-4567"}
    assert props["Email"] == {"email": "office@lyons.example"}
    assert props["Website"] == {"url": "https://lyons.example"}
    assert "rich_text" in props["Notes"]
    assert saved.phone == "555-123-4567"
    assert saved.email == "office@lyons.example"
    assert saved.website == "https://lyons.example"


def test_empty_contact_fields_are_sent_as_null(store: NotionTaskStore) -> None:
    store.upsert_contractor(
        Contractor(contractor_id="ctr-9", name="Placeholder plumber", area="Plumbing")
    )
    props = store._client.pages.update.call_args.kwargs["properties"]
    assert props["Phone"] == {"phone_number": None}
    assert props["Email"] == {"email": None}
    assert props["Website"] == {"url": None}


def test_reads_phone_email_url_property_types() -> None:
    c = page_to_contractor(
        _page(
            {
                "Name": {"type": "title", "title": [{"plain_text": "Acme HVAC"}]},
                "Trade": {"type": "select", "select": {"name": "HVAC"}},
                "Phone": {"type": "phone_number", "phone_number": "555-0000"},
                "Email": {"type": "email", "email": "hi@acme.example"},
                "Website": {"type": "url", "url": "https://acme.example"},
                "Active": {"type": "checkbox", "checkbox": True},
            }
        )
    )
    assert (c.phone, c.email, c.website) == ("555-0000", "hi@acme.example", "https://acme.example")


def test_reads_empty_and_legacy_text_contact_fields() -> None:
    c = page_to_contractor(
        _page(
            {
                "Name": {"type": "title", "title": [{"plain_text": "Old row"}]},
                "Phone": {"type": "phone_number", "phone_number": None},
                "Email": {"type": "rich_text", "rich_text": [{"plain_text": "a@b.example"}]},
                "Website": {"type": "url", "url": None},
            }
        )
    )
    assert (c.phone, c.email, c.website) == ("", "a@b.example", "")
