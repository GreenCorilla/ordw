from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class PageRecord:
    id: str
    page_id: str
    title: str
    markdown: str
    plain_text: str
    source_url: str | None
    content_url: str | None
    site_id: str
    section_name: str | None
    notebook_name: str | None
    created_at: str | None
    last_modified_at: str | None
    ingested_at: str
    source_doc_id: str | None
    metadata_json: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass
class ChunkRecord:
    id: str
    page_id: str
    title: str
    chunk_index: int
    text: str
    source_url: str | None
    section_name: str | None
    notebook_name: str | None
    last_modified_at: str | None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)
