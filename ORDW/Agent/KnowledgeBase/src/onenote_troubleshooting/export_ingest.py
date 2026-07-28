from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .chunking import chunk_pages
from .config import Settings
from .delta_store import DeltaStore
from .markdown import html_to_clean_markdown, markdown_to_plain_text
from .models import PageRecord, utc_now_iso
from .sharepoint import parse_sharepoint_url


@dataclass
class ExportIngestResult:
    pages_written: int
    chunks_written: int
    source_files_read: int


class ExportIngestPipeline:
    """Ingest OneNote page exports produced by Logic Apps, Power Automate, or manual export."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.store = DeltaStore(settings.delta_pages_path, settings.delta_chunks_path)

    def ingest_path(self, source_path: Path, *, mode: str = "overwrite") -> ExportIngestResult:
        payloads = list(read_export_payloads(source_path))
        target = parse_sharepoint_url(self.settings.sharepoint_url)
        ingested_at = utc_now_iso()
        pages = [
            payload_to_page_record(
                payload,
                ingested_at=ingested_at,
                default_site_id=target.site_path or target.hostname,
                default_source_doc_id=target.source_doc_id,
            )
            for payload in payloads
        ]
        chunks = chunk_pages(
            pages,
            max_chars=self.settings.chunk_max_chars,
            overlap_chars=self.settings.chunk_overlap_chars,
        )
        pages_written = self.store.write_pages(pages, mode=mode)
        chunks_written = self.store.write_chunks(chunks, mode=mode)
        return ExportIngestResult(
            pages_written=pages_written,
            chunks_written=chunks_written,
            source_files_read=len(payloads),
        )


def read_export_payloads(source_path: Path) -> Iterable[dict[str, object]]:
    if source_path.is_file():
        yield _read_json(source_path)
        return

    if not source_path.exists():
        raise FileNotFoundError(f"Export path does not exist: {source_path}")

    for file_path in sorted(source_path.rglob("*.json")):
        yield _read_json(file_path)


def payload_to_page_record(
    payload: dict[str, object],
    *,
    ingested_at: str,
    default_site_id: str,
    default_source_doc_id: str | None,
) -> PageRecord:
    title = _first_string(payload, "title", "pageTitle", default="Untitled OneNote page")
    html = _first_string(payload, "html", "contentHtml", "pageHtml", default="")
    page_id = _first_string(payload, "pageId", "id", default=_stable_id(title, html))
    markdown = _first_string(payload, "markdown", "contentMarkdown", default="")
    if not markdown:
        markdown = html_to_clean_markdown(html, title=title)

    source_url = _first_optional_string(payload, "sourceUrl", "oneNoteWebUrl", "webUrl", "url")
    content_url = _first_optional_string(payload, "contentUrl")
    section_name = _first_optional_string(payload, "sectionName", "section")
    notebook_name = _first_optional_string(payload, "notebookName", "notebook")
    created_at = _first_optional_string(payload, "createdAt", "createdTime", "createdDateTime")
    last_modified_at = _first_optional_string(
        payload,
        "lastModifiedAt",
        "lastModifiedTime",
        "lastModifiedDateTime",
    )
    site_id = _first_string(payload, "siteId", default=default_site_id)
    source_doc_id = _first_optional_string(payload, "sourceDocId", "sourceDocumentId") or default_source_doc_id

    return PageRecord(
        id=page_id,
        page_id=page_id,
        title=title,
        markdown=markdown,
        plain_text=markdown_to_plain_text(markdown),
        source_url=source_url,
        content_url=content_url,
        site_id=site_id,
        section_name=section_name,
        notebook_name=notebook_name,
        created_at=created_at,
        last_modified_at=last_modified_at,
        ingested_at=ingested_at,
        source_doc_id=source_doc_id,
        metadata_json=json.dumps(payload, default=str),
    )


def _read_json(file_path: Path) -> dict[str, object]:
    with file_path.open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object in {file_path}")
    return value


def _first_string(payload: dict[str, object], *keys: str, default: str) -> str:
    value = _first_optional_string(payload, *keys)
    return value if value is not None else default


def _first_optional_string(payload: dict[str, object], *keys: str) -> str | None:
    for key in keys:
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _stable_id(title: str, html: str) -> str:
    import hashlib

    digest = hashlib.sha256(f"{title}:{html}".encode("utf-8")).hexdigest()[:24]
    return f"export:{digest}"
