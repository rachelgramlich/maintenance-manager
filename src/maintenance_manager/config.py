from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(_REPO_ROOT / ".env", _REPO_ROOT / ".streamlit" / "secrets.toml"),
        env_file_encoding="utf-8",
        env_prefix="",
        extra="ignore",
    )

    timezone: str = "America/New_York"
    notion_api_key: str = Field(default="", validation_alias="NOTION_API_KEY")
    notion_tasks_ds_id: str = Field(default="", validation_alias="TASKS_DS_ID")
    notion_contractors_ds_id: str = Field(default="", validation_alias="CONTRACTORS_DS_ID")
    notion_completions_ds_id: str = Field(default="", validation_alias="COMPLETIONS_DS_ID")
    xlsx_path: Path | None = Field(default=None, validation_alias="XLSX_PATH")
    github_feedback_token: str = Field(default="", validation_alias="GITHUB_FEEDBACK_TOKEN")
    github_feedback_repository: str = Field(
        default="rachelgramlich/maintenance-manager",
        validation_alias="GITHUB_FEEDBACK_REPOSITORY",
    )
    # Notion page that groups the [MM] databases; linked from the sidebar.
    notion_hub_url: str = Field(
        default="https://app.notion.com/p/41deab9e05398149bde2d52d4d86f912",
        validation_alias="NOTION_HUB_URL",
    )
    require_auth: bool = False
    auth_email_allowlist: str = ""

    @field_validator(
        "notion_tasks_ds_id",
        "notion_contractors_ds_id",
        "notion_completions_ds_id",
        mode="before",
    )
    @classmethod
    def _strip_notion_collection_prefix(cls, value: object) -> object:
        if isinstance(value, str):
            return value.replace("collection://", "").strip()
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
