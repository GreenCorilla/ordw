from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables or a .env file."""

    sharepoint_url: str = Field(alias="ONENOTE_SHAREPOINT_URL")

    graph_auth_mode: Literal["device_code", "client_credentials"] = Field(
        default="device_code", alias="GRAPH_AUTH_MODE"
    )
    graph_tenant_id: str | None = Field(default=None, alias="GRAPH_TENANT_ID")
    graph_client_id: str | None = Field(default=None, alias="GRAPH_CLIENT_ID")
    graph_client_secret: SecretStr | None = Field(default=None, alias="GRAPH_CLIENT_SECRET")
    graph_scopes: str = Field(
        default="Notes.Read.All Sites.Read.All offline_access", alias="GRAPH_SCOPES"
    )
    graph_base_url: str = Field(default="https://graph.microsoft.com/v1.0", alias="GRAPH_BASE_URL")

    pipeline_data_dir: Path = Field(default=Path("data"), alias="PIPELINE_DATA_DIR")
    delta_pages_path: Path = Field(default=Path("data/delta/pages"), alias="DELTA_PAGES_PATH")
    delta_chunks_path: Path = Field(default=Path("data/delta/chunks"), alias="DELTA_CHUNKS_PATH")
    retrieval_index_path: Path = Field(
        default=Path("data/index/troubleshooting_index.joblib"),
        alias="RETRIEVAL_INDEX_PATH",
    )

    azure_storage_account_url: str | None = Field(default=None, alias="AZURE_STORAGE_ACCOUNT_URL")
    azure_storage_container: str | None = Field(default=None, alias="AZURE_STORAGE_CONTAINER")
    azure_storage_prefix: str = Field(default="onenote/exports/", alias="AZURE_STORAGE_PREFIX")

    azure_search_endpoint: str | None = Field(default=None, alias="AZURE_SEARCH_ENDPOINT")
    azure_search_index_name: str | None = Field(default="ordw-knowledge-base", alias="AZURE_SEARCH_INDEX_NAME")
    retrieval_backend: Literal["local", "azure_search"] = Field(default="local", alias="RETRIEVAL_BACKEND")
    azure_search_admin_key: SecretStr | None = Field(default=None, alias="AZURE_SEARCH_ADMIN_KEY")
    azure_search_query_key: SecretStr | None = Field(default=None, alias="AZURE_SEARCH_QUERY_KEY")

    openai_api_key: SecretStr | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_base_url: str | None = Field(default=None, alias="OPENAI_BASE_URL")
    chat_model: str = Field(default="gpt-4.1-mini", alias="CHAT_MODEL")

    page_batch_size: int = Field(default=100, alias="PAGE_BATCH_SIZE")
    chunk_max_chars: int = Field(default=1400, alias="CHUNK_MAX_CHARS")
    chunk_overlap_chars: int = Field(default=180, alias="CHUNK_OVERLAP_CHARS")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @property
    def scopes(self) -> list[str]:
        return [scope for scope in self.graph_scopes.split() if scope]


def load_settings(env_file: str | Path | None = None) -> Settings:
    if env_file:
        return Settings(_env_file=env_file)
    return Settings()
